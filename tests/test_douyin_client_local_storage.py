# -*- coding: utf-8 -*-
from unittest.mock import AsyncMock

import pytest

from media_platform.douyin import client as douyin_client_module
from media_platform.douyin.client import DouYinClient


class NavigatingPage:
    def __init__(self):
        self.evaluate_calls = 0

    async def wait_for_load_state(self, *_args, **_kwargs):
        return None

    async def evaluate(self, _expression):
        self.evaluate_calls += 1
        if self.evaluate_calls == 1:
            raise RuntimeError("Execution context was destroyed, most likely because of a navigation")
        return {"HasUserLogin": "1"}


class FailingPage:
    async def wait_for_load_state(self, *_args, **_kwargs):
        return None

    async def evaluate(self, _expression):
        raise RuntimeError("Execution context was destroyed, most likely because of a navigation")


def _make_client(page) -> DouYinClient:
    return DouYinClient(
        headers={"User-Agent": "test-user-agent", "Cookie": "a=1"},
        playwright_page=page,
        cookie_dict={},
    )


@pytest.mark.asyncio
async def test_local_storage_read_retries_when_navigation_destroys_context():
    page = NavigatingPage()
    client = _make_client(page)

    local_storage = await client._get_local_storage(retries=2)

    assert local_storage == {"HasUserLogin": "1"}
    assert page.evaluate_calls == 2


@pytest.mark.asyncio
async def test_pong_falls_back_to_cookies_when_local_storage_keeps_failing(monkeypatch):
    client = _make_client(FailingPage())
    convert_cookies = AsyncMock(return_value=("", {"LOGIN_STATUS": "1"}))
    monkeypatch.setattr(douyin_client_module.utils, "convert_browser_context_cookies", convert_cookies)

    assert await client.pong(browser_context=object()) is True  # type: ignore[arg-type]
    convert_cookies.assert_awaited_once()
