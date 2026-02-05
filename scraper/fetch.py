import logging
import asyncio
import http

from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser

from typing import Optional, Union

import aiohttp


log = logging.getLogger("fetcher")
log.setLevel(logging.INFO)

handler = logging.StreamHandler()
formatter = logging.Formatter("[%(levelname)s] %(message)s")
handler.setFormatter(formatter)
log.addHandler(handler)


class RobotsCache:
    """Простой кеш RobotFileParser'ов. Thread‑/async‑safe."""
    def __init__(self) -> None:
        self._cache: dict[str, RobotFileParser] = {}

    async def can_fetch(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        target: str,
        timeout: aiohttp.ClientTimeout,
        user_agent: str,
    ) -> bool:
        parsed = urlparse(base_url)
        host = f"{parsed.scheme}://{parsed.netloc}"

        if host not in self._cache:
            robots_url = urljoin(host, "/robots.txt")
            try:
                async with session.get(
                    robots_url,
                    timeout=timeout
                ) as response:
                    txt = await response.text()

            except Exception as e:
                log.warning(
                    'Can\'t fetch responseonse data from %s. '
                    'Got exception "%s"', base_url, e)

                # Чего-то нужно придумать по обработке ошибок сети
                txt = ""

            rp = RobotFileParser()
            rp.set_url(robots_url)
            rp.parse(txt.splitlines())

            self._cache[host] = rp

        return self._cache[host].can_fetch(user_agent, target)


async def fetch(
    session: aiohttp.ClientSession,
    url: str,
    timeout: aiohttp.ClientTimeout,
    retries: int,
    backoff: float
) -> Optional[Union[str, bytes]]:
    """Делает GET-запрос с повтором и определением типа контента.

    Returns:
        str – уже декодированный текст
        bytes – бинарный контент (pdf, xl*, doc*,..)
        None – не удалось получить ответ
    """
    for attempt in range(retries + 1):
        try:
            async with session.get(url, timeout=timeout) as response:
                if response.status != http.HTTPStatus.OK:
                    raise aiohttp.ClientResponseError(
                        response.request_info,
                        response.history,
                        status=response.status,
                        message=f"Bad status {response.status}",
                    )

                ctype = response.headers.get("Content-Type", "").lower()
                if any(ct in ctype for ct in (
                    "application/pdf",
                    "application/octet-stream",
                    "image/",
                    "application/msword",
                    "application/vnd.openxmlformats-officedocument"
                )):
                    return await response.read()

                try:
                    return await response.text(encoding=response.charset)
                except UnicodeDecodeError:
                    raw = await response.read()
                    return raw.decode("latin-1", errors="replace")

        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            if attempt == retries:
                log.error("Final failure for %s: %s", url, exc)
                return None

            delay = backoff * (2 ** attempt)
            log.info(
                "Retry %s in %.2f sec (attempt %d)",
                url, delay, attempt + 1
            )

            await asyncio.sleep(delay)
