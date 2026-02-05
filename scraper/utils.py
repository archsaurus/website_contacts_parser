from typing import Optional

from urllib.parse import urlparse, urljoin, urldefrag
from urllib.parse import ParseResult

from bs4 import BeautifulSoup


def _normalize_scheme(
    target: ParseResult,
    base: ParseResult
) -> ParseResult:
    """Приводит схему относительного URL к схеме
    абсолютного URL относительно протокола."""
    if not target.scheme:
        target = target._replace(scheme=base.scheme)
    return target


def is_internal_link(
    base: str,
    link: str,
    ignore_www: Optional[bool] = True
) -> bool:
    """Проверяет принадлежность ссылке данному домену.

    Возвращает `True`, если *link* относится к тому же протоколу и домену,
    что и *base* (опционально игнорируя префикс `www`).

    Args:
    base (str): Базовый URL (обычно URL текущей страницы).
    link (str): Ссылка, полученная из атрибута `href`.
    ignore_www (Optional[bool]): Если `True` (по умолчанию), \
        сравнение `netloc` игнорирует начальное `www`. \
        Это удобно для сайтов, где оба варианта работают.

    Returns:
        bool:
            `True` – ссылка внутренняя,
            `False` – внешняя.
    """
    base_parsed = urlparse(base)
    # Приводим относительную ссылку к абсолютному виду
    target = urljoin(base, link)
    target_parsed = urlparse(target)

    # Протокольно‑относительные ссылки (//example.com) → заполняем схему
    target_parsed = _normalize_scheme(target_parsed, base_parsed)

    # Оставляем только http/https
    if target_parsed.scheme not in {"http", "https"}:
        return False

    base_netloc = base_parsed.netloc.lower()
    target_netloc = target_parsed.netloc.lower()

    if ignore_www:
        base_netloc = base_netloc.removeprefix("www.")
        target_netloc = target_netloc.removeprefix("www.")

    return (
        base_parsed.scheme == target_parsed.scheme
        and base_netloc == target_netloc
    )


def discover_links(
    base_url: str,
    soup: BeautifulSoup
) -> set[str]:
    links = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        href, _ = urldefrag(href)  # drop #fragment

        if not href:
            continue

        if is_internal_link(base_url, href):
            links.add(urljoin(base_url, href))

    return links
