import pytest

import aiohttp

from aioresponses import aioresponses

from scraper.fetch import fetch


@pytest.mark.asyncio
async def test_fetch_text_success():
    url = "http://example.com/page"
    body = "<html><title>Test</title></html>"

    with aioresponses() as m:
        m.get(
            url,
            status=200,
            body=body,
            headers={"Content-Type": "text/html; charset=utf-8"}
        )

        async with aiohttp.ClientSession() as sess:
            data = await fetch(
                sess,
                url,
                timeout=aiohttp.ClientTimeout(total=5),
                retries=0,
                backoff=0.1,
            )

    assert isinstance(data, str)
    assert "Test" in data


@pytest.mark.asyncio
async def test_fetch_binary():
    url = "http://example.com/file.pdf"
    pdf_bytes = b"%PDF-1.4 binary data ..."

    with aioresponses() as m:
        m.get(
            url,
            status=200,
            body=pdf_bytes,
            headers={"Content-Type": "application/pdf"}
        )

        async with aiohttp.ClientSession() as sess:
            data = await fetch(
                sess,
                url,
                timeout=aiohttp.ClientTimeout(total=5),
                retries=0,
                backoff=0.1,
            )

    assert isinstance(data, bytes)
    assert data.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_fetch_retry(monkeypatch):
    url = "http://example.com/flaky"
    # первый запрос – timeout, второй – OK

    with aioresponses() as m:
        m.get(
            url,
            exception=aiohttp.ClientConnectorError(
                None, OSError("boom")
            )
        )

        m.get(
            url,
            status=200,
            body="ok",
            headers={"Content-Type": "text/plain"}
        )

        async with aiohttp.ClientSession() as sess:
            data = await fetch(
                sess,
                url,
                timeout=aiohttp.ClientTimeout(total=1),
                retries=1,
                backoff=0.01,
            )

    assert data == "ok"
