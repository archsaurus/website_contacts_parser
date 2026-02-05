import pytest # noqa

from aioresponses import aioresponses

from scraper.crawler import Crawler
from scraper.config import ScraperConfig


@pytest.mark.asyncio
async def test_crawler_simple_flow(monkeypatch):
    cfg = ScraperConfig(
        url="http://site.com",
        request_timeout=5.0,
        depth=1,
        workers_count=2,
        user_agent="TestBot/0.1",
        save_binary=False,
        output_pretty=False,
        retry_count=0,
        retry_backoff=0.1,
    )

    html_root = """
    <html><body>
      <a href="/page1">page1</a>
      <a href="/pdfdoc.pdf">pdf</a>
    </body></html>
    """

    html_page1 = """
    <html>
        <head>
            <meta
                name="description"
                content="mail: user@site.com"
            >
        </head>
    </html>
    """

    with aioresponses() as m:
        # robots.txt – разрешаем всё
        m.get(
            "http://site.com/robots.txt",
            status=200,
            body="User-agent: *\nAllow: /"
        )

        # главная страница
        m.get(
            "http://site.com",
            status=200,
            body=html_root,
            headers={"Content-Type": "text/html; charset=utf-8"}
        )

        # /page1
        m.get(
            "http://site.com/page1",
            status=200,
            body=html_page1,
            headers={"Content-Type": "text/html; charset=utf-8"}
        )

        # /pdfdoc.pdf – бинарный
        m.get(
            "http://site.com/pdfdoc.pdf",
            status=200,
            body=b"%PDF-1.4",
            headers={"Content-Type": "application/pdf"}
        )

        crawler = Crawler(cfg)
        await crawler.run()

    emails = [r["email"] for r in crawler.results if r["email"]]
    assert "user@site.com" in emails

    # бинарный файл не попадает в results (по умолчанию)
    assert not any(r["url"].endswith(".pdf") for r in crawler.results)
