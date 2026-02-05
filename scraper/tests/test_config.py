import pytest

from scrapper.config import ScraperConfig


@pytest.fixture
def config() -> ScraperConfig:
    return ScraperConfig(
        url="http://example.com",
        request_timeout=5.0,
        depth=1,
        workers_count=2,
        user_agent="TestAgent/0.1",
        save_binary=False,
        output_pretty=False,
        retry_count=1,
        retry_backoff=0.1,
    )
