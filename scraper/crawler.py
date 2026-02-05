# region Imports and configuration
import logging
import asyncio
import json
import uuid
import sys
import os

import pathlib

from collections import deque

import aiohttp

from config import ScraperConfig

from utils import discover_links

from fetch import RobotsCache
from fetch import fetch

from parser import parse_html, extract_contacts


log = logging.getLogger("crawler")
log.setLevel(logging.INFO)

handler = logging.StreamHandler()
formatter = logging.Formatter("[%(levelname)s] %(message)s")
handler.setFormatter(formatter)
log.addHandler(handler)
# endregion


class Crawler:
    """Краулер
      * соблюдает robots.txt,
      * ограничивает количество одновременных запросов,
      * умеет работать с бинарными файлами (pdf, doc* и прочие),
      * извлекает e‑mail и телефон из HTML‑страниц.
    """

    def __init__(self, args: ScraperConfig):
        self.visited: set[str] = set()

        self.args = args

        self.to_visit: deque[tuple[str, int]] = deque()
        self.to_visit.append((args.url, 0))

        self.results: dict[str, set[str]] = {
            'emails': set(),
            'phones': set()
        }

        self.robots = RobotsCache()

        if self.args.save_binary:
            self.download_dir = pathlib.Path("downloads")
            self.download_dir.mkdir(exist_ok=True)

    async def run(self) -> None:
        """Запуск всех воркеров и вывод результата."""
        timeout = aiohttp.ClientTimeout(total=self.args.request_timeout)
        connector = aiohttp.TCPConnector(limit=self.args.workers_count)

        async with aiohttp.ClientSession(
            headers={"User-Agent": self.args.user_agent},
            timeout=timeout,
            connector=connector,
            trust_env=True,
        ) as session:
            async def worker() -> None:
                while True:
                    try:
                        url, depth = self.to_visit.popleft()

                    except IndexError:
                        # Очередь пуста – закрываем процесс
                        return

                    if url in self.visited:
                        continue

                    self.visited.add(url)

                    await self._process_url(session, url, depth)

            workers = [
                asyncio.create_task(worker())
                for _ in range(self.args.workers_count)
            ]

            await asyncio.gather(*workers)

        output_file = os.path.abspath(self.args.output_file)

        if os.path.exists(output_file):
            if os.path.isfile(output_file):
                log.error('The file "%s" is already exist', output_file)

                filename = os.path.basename(output_file).split('.')[0]
                unique_file_path = f"{filename}.{uuid.uuid4().hex}.json"
                log.info('The dump will be saved as "%s"', unique_file_path)
                with open(unique_file_path, 'x', encoding='utf-8') as fd:
                    self._output_json(file=fd)

                log.info(
                    'Dump writing has successfully done to file "%s".',
                    unique_file_path
                )
            else:
                log.error('The path "%s" is not a file', output_file)

        else:
            with open(output_file, 'x', encoding='utf-8') as fd:
                self._output_json(file=fd)
            log.info(
                'Dump writing has successfully done to file "%s".',
                output_file
            )

    @staticmethod
    def _normalize_url(url: str) -> str:
        """Убирает фрагменты, приводит к обычному виду."""
        parsed = aiohttp.client_reqrep.URL(url).with_fragment('')
        return str(parsed)

    @staticmethod
    def _make_filename(url: str) -> str:
        """Формирует безопасное имя файла из URL.

        Примеры:
            https://example.com/docs/file.pdf --> file.pdf
            https://example.com/ --> index.html
        """
        parsed = aiohttp.client_reqrep.URL(url)
        name = parsed.path.rsplit("/", 1)[-1] or 'index.html'

        if '.' not in name:
            name += '.bin'
        return name.replace('/', '_')

    @staticmethod
    def _results_as_serializable(url: str, data: dict) -> dict:
        """Возвращает копию results, где все set → list (отсортировано)."""
        return {
                'url': url,
                'emails': list(data['emails']),
                'phones': list(data['phones']),
            }

    def _output_json(self, file: sys.TextIO = sys.stdout) -> None:
        """Выводит результаты в JSON (pretty‑print или compact)."""
        if self.args.output_pretty:
            payload = json.dumps(
                self._results_as_serializable(self.args.url, self.results),
                indent=2 if self.args.output_pretty else None,
                separators=(',', ':') if not self.args.output_pretty else None,
                ensure_ascii=False
            )

        print(payload, file=file)

    async def _process_url(
        self,
        session: aiohttp.ClientSession,
        url: str,
        depth: int
    ) -> None:
        """Выполняет один шаг обхода."""
        # robots.txt
        if not await self.robots.can_fetch(
            session,
            base_url=self.args.url,
            target=url,
            timeout=self.args.aiohttp_timeout,
            user_agent=self.args.user_agent,
        ):
            log.info('Disallowed by robots.txt: %s', url)
            return

        data = await fetch(
            session,
            url,
            timeout=self.args.aiohttp_timeout,
            retries=self.args.retry_count,
            backoff=self.args.retry_backoff,
        )

        if data is None:
            return

        if isinstance(data, bytes):
            if self.args.save_binary:
                filename = self._make_filename(url)
                path = self.download_dir / filename
                path.write_bytes(data)

                log.info('Saved binary "%s" to "%s"', url, path)

            return

        soup = parse_html(data)
        emails, phones = extract_contacts(soup)

        log.info(
            'Found %d e‑mail, %d phones on %s',
            len(emails), len(phones), url
        )

        self.results['emails'].update(emails)
        self.results['phones'].update(phones)

        # Добавляем новые ссылки, если глубина позволяет
        if depth < self.args.depth:
            for nxt in discover_links(url, soup):
                norm = self._normalize_url(nxt)
                if norm not in self.visited:
                    self.to_visit.append((norm, depth + 1))
