#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Async site‑wide contact scraper that returns JSON."""

# region imports
import argparse
import logging

from urllib.parse import urlparse

from cli import parse
from crawler import Crawler

import asyncio
# endregion


# region logging
log = logging.getLogger("scraper")
log.setLevel(logging.INFO)

handler = logging.StreamHandler()
formatter = logging.Formatter("[%(levelname)s] %(message)s")
handler.setFormatter(formatter)
log.addHandler(handler)
# endregion


def main(args: argparse.Namespace):
    start = args.url

    parsed = urlparse(start)
    if not parsed.scheme:
        start = "https://" + start

    log.info("Starting on: %s", start)
    asyncio.run(Crawler(args).run())
    log.info("Done.")


if __name__ == "__main__":
    main(parse())
