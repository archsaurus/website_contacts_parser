from __future__ import annotations

from dataclasses import dataclass

import aiohttp


@dataclass(slots=True)
class ScraperConfig:
    url: str
    output_file: str
    request_timeout: float = 15.0
    depth: int = 4
    workers_count: int = 10
    user_agent: str = "ContactScraper/1.0"
    save_binary: bool = False
    output_pretty: bool = True
    retry_count: int = 3
    retry_backoff: float = 1.5

    @property
    def aiohttp_timeout(self) -> aiohttp.ClientTimeout:
        return aiohttp.ClientTimeout(total=self.request_timeout)
