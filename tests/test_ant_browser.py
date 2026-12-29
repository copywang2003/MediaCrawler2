# -*- coding: utf-8 -*-
import json

import httpx
import pytest

from tools.ant_browser import AntBrowserClient, AntBrowserError


@pytest.mark.asyncio
async def test_ant_browser_runtime_session_posts_selector_and_returns_port():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["api_key"] = request.headers.get("X-Ant-Api-Key")
        captured["payload"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "ok": True,
                "profileId": "profile-1",
                "profileName": "dy-a",
                "debugPort": 9333,
                "debugReady": True,
                "ready": True,
                "cdpPort": 19900,
                "cdpUrl": "http://127.0.0.1:19900",
                "directDebugUrl": "http://127.0.0.1:9333",
            },
        )

    client = AntBrowserClient(
        "127.0.0.1:19900",
        api_key="secret",
        transport=httpx.MockTransport(handler),
    )

    runtime = await client.open_runtime_session(
        profile_id="profile-1",
        start_urls=["https://www.douyin.com"],
        launch_args=["--window-size=1920,1080"],
        timeout_seconds=3,
    )

    assert captured["path"] == "/api/runtime/session"
    assert captured["api_key"] == "secret"
    assert captured["payload"] == {
        "profileId": "profile-1",
        "matchMode": "unique",
        "timeoutMs": 3000,
        "startUrls": ["https://www.douyin.com"],
        "launchArgs": ["--window-size=1920,1080"],
    }
    assert runtime.connect_port == 9333
    assert runtime.profile_name == "dy-a"


@pytest.mark.asyncio
async def test_ant_browser_requires_profile_selector():
    client = AntBrowserClient(
        "http://127.0.0.1:19900",
        transport=httpx.MockTransport(lambda request: httpx.Response(500)),
    )

    with pytest.raises(AntBrowserError) as exc_info:
        await client.open_runtime_session()

    assert "profile selector is empty" in str(exc_info.value)


@pytest.mark.asyncio
async def test_ant_browser_not_ready_raises_actionable_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            202,
            json={
                "ok": True,
                "profileId": "profile-1",
                "debugPort": 9333,
                "debugReady": False,
                "ready": False,
                "waitTimedOut": True,
                "runtimeWarning": "debug port not ready",
            },
        )

    client = AntBrowserClient(
        "http://127.0.0.1:19900",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(AntBrowserError) as exc_info:
        await client.open_runtime_session(profile_id="profile-1")

    assert "debug port not ready" in str(exc_info.value)
