# -*- coding: utf-8 -*-

import config
import pytest
from cmd_arg import parse_cmd


@pytest.mark.asyncio
async def test_ant_browser_cli_sets_runtime_config():
    await parse_cmd(
        [
            "--platform",
            "dy",
            "--cdp_browser_provider",
            "ant",
            "--ant_browser_api_base",
            "http://127.0.0.1:19900",
            "--ant_browser_profile_id",
            "profile-1",
            "--ant_browser_api_key",
            "secret",
        ]
    )

    assert config.CDP_BROWSER_PROVIDER == "ant"
    assert config.ANT_BROWSER_API_BASE == "http://127.0.0.1:19900"
    assert config.ANT_BROWSER_PROFILE_ID == "profile-1"
    assert config.ANT_BROWSER_API_KEY == "secret"
