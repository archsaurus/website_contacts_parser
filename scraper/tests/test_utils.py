import pytest # noqa

from bs4 import BeautifulSoup
from utils import is_internal_link, discover_links


def test_is_internal_link():
    base = "https://example.com/path/"
    assert is_internal_link(base, "/about")
    assert not is_internal_link(base, "https://other.com/")


def test_is_internal_link_basic():
    base = "https://example.com/dir/page.html"
    assert is_internal_link(base, "/about")
    assert is_internal_link(base, "https://example.com/contact")
    assert not is_internal_link(base, "http://other.com/")
    assert not is_internal_link(base, "mailto:someone@example.com")


def test_is_internal_link_www():
    base = "https://www.example.com/"
    assert is_internal_link(base, "https://example.com/")
    assert is_internal_link(base, "https://www.example.com/")


def test_is_internal_link_protocol_relative():
    base = "https://example.com/"
    assert is_internal_link(base, "//example.com/other")


def test_discover_links_basic():
    html = """
    <a href="/a">A</a>
    <a href="https://example.com/b">B</a>
    <a href="http://other.com/c">C</a>
    <a href="#fragment">Fragment</a>
    <a href="mailto:mail@example.com">Mail</a>
    """
    soup = BeautifulSoup(html, "html.parser")
    links = discover_links("https://example.com/", soup)
    assert "https://example.com/a" in links
    assert "https://example.com/b" in links
    assert "http://other.com/c" not in links
    assert "mailto:mail@example.com" not in links
