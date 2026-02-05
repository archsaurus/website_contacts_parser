import pytest # noqa

import sys

from scrapper.cli import parse_cli


def test_cli_parses_bool_flags(monkeypatch):
    argv = [
        "prog",
        "--url", "http://example.com",
        "--save-binary",
        "--output-pretty",
    ]

    monkeypatch.setattr(sys, "argv", argv)
    cfg = parse_cli()

    assert cfg.save_binary is True
    assert cfg.output_pretty is True
    assert cfg.url == "http://example.com"


def test_cli_defaults(monkeypatch):
    argv = ["prog", "--url", "http://example.com"]

    monkeypatch.setattr(sys, "argv", argv)
    cfg = parse_cli()

    assert cfg.save_binary is False
    assert cfg.retry_count == 3
    assert cfg.retry_backoff == 1.5
