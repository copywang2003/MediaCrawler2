# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlparse

import httpx


class AntBrowserError(RuntimeError):
    """Raised when Ant-Browser LaunchServer cannot provide a ready CDP session."""


@dataclass(frozen=True)
class AntBrowserRuntime:
    profile_id: str
    profile_name: str
    debug_port: int
    cdp_port: int
    cdp_url: str
    direct_debug_url: str
    ready: bool
    wait_timed_out: bool
    runtime_warning: str = ""

    @property
    def connect_port(self) -> int:
        """Prefer the direct browser debug port, fallback to LaunchServer's CDP proxy port."""
        return self.debug_port or self.cdp_port or _port_from_url(self.direct_debug_url) or _port_from_url(self.cdp_url)


class AntBrowserClient:
    """Client for Ant-Browser LaunchServer automation APIs."""

    def __init__(
        self,
        api_base: str,
        api_key: str = "",
        api_key_header: str = "X-Ant-Api-Key",
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        api_base = api_base.strip().rstrip("/")
        if api_base and not api_base.startswith(("http://", "https://")):
            api_base = f"http://{api_base}"
        self.api_base = api_base
        self.api_key = api_key.strip()
        self.api_key_header = api_key_header.strip() or "X-Ant-Api-Key"
        self._transport = transport

    async def open_runtime_session(
        self,
        *,
        profile_id: str = "",
        profile_name: str = "",
        launch_code: str = "",
        key: str = "",
        match_mode: str = "unique",
        start_urls: Optional[list[str]] = None,
        launch_args: Optional[list[str]] = None,
        proxy_id: str = "",
        proxy_config: str = "",
        background: bool = False,
        timeout_seconds: int = 60,
    ) -> AntBrowserRuntime:
        if not self.api_base:
            raise AntBrowserError("ANT_BROWSER_API_BASE is empty")

        payload = self._build_runtime_session_payload(
            profile_id=profile_id,
            profile_name=profile_name,
            launch_code=launch_code,
            key=key,
            match_mode=match_mode,
            start_urls=start_urls or [],
            launch_args=launch_args or [],
            proxy_id=proxy_id,
            proxy_config=proxy_config,
            background=background,
            timeout_seconds=timeout_seconds,
        )

        request_timeout = max(10, timeout_seconds + 5)
        async with httpx.AsyncClient(
            base_url=self.api_base,
            headers=self._headers(),
            timeout=request_timeout,
            transport=self._transport,
        ) as client:
            response = await client.post("/api/runtime/session", json=payload)

        data = self._decode_response(response)
        runtime = self._parse_runtime(data)
        if not runtime.ready:
            detail = runtime.runtime_warning or data.get("lastError") or data.get("error") or "debug port is not ready"
            raise AntBrowserError(
                f"Ant-Browser profile is not ready for CDP attach: {detail}"
            )
        if runtime.connect_port <= 0:
            raise AntBrowserError(
                "Ant-Browser runtime is ready but no CDP port was returned "
                "(debugPort/cdpPort/cdpUrl are empty)"
            )
        return runtime

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            return {}
        return {self.api_key_header: self.api_key}

    def _build_runtime_session_payload(
        self,
        *,
        profile_id: str,
        profile_name: str,
        launch_code: str,
        key: str,
        match_mode: str,
        start_urls: list[str],
        launch_args: list[str],
        proxy_id: str,
        proxy_config: str,
        background: bool,
        timeout_seconds: int,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if launch_code.strip():
            payload["code"] = launch_code.strip()
        if key.strip():
            payload["key"] = key.strip()
        if profile_id.strip():
            payload["profileId"] = profile_id.strip()
        if profile_name.strip():
            payload["profileName"] = profile_name.strip()
        if match_mode.strip():
            payload["matchMode"] = match_mode.strip().lower()

        if not any(payload.get(field) for field in ("code", "key", "profileId", "profileName")):
            raise AntBrowserError(
                "Ant-Browser profile selector is empty. Configure one of "
                "ANT_BROWSER_PROFILE_ID, ANT_BROWSER_PROFILE_NAME, ANT_BROWSER_LAUNCH_CODE, or ANT_BROWSER_KEY."
            )

        payload["timeoutMs"] = max(1, timeout_seconds) * 1000
        if start_urls:
            payload["startUrls"] = [item.strip() for item in start_urls if item.strip()]
        if launch_args:
            payload["launchArgs"] = [item.strip() for item in launch_args if item.strip()]
        if proxy_id.strip():
            payload["proxyId"] = proxy_id.strip()
        if proxy_config.strip():
            payload["proxyConfig"] = proxy_config.strip()
        if background:
            payload["background"] = True
        return payload

    def _decode_response(self, response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            raise AntBrowserError(
                f"Ant-Browser LaunchServer returned non-JSON response: HTTP {response.status_code} {response.text[:200]}"
            ) from exc

        if response.status_code not in (200, 202) or not data.get("ok"):
            error = data.get("error") or response.text[:200]
            raise AntBrowserError(
                f"Ant-Browser LaunchServer request failed: HTTP {response.status_code} {error}"
            )
        return data

    def _parse_runtime(self, data: dict[str, Any]) -> AntBrowserRuntime:
        return AntBrowserRuntime(
            profile_id=str(data.get("profileId") or ""),
            profile_name=str(data.get("profileName") or ""),
            debug_port=_to_int(data.get("debugPort")),
            cdp_port=_to_int(data.get("cdpPort")),
            cdp_url=str(data.get("cdpUrl") or ""),
            direct_debug_url=str(data.get("directDebugUrl") or ""),
            ready=bool(data.get("ready", data.get("debugReady"))),
            wait_timed_out=bool(data.get("waitTimedOut")),
            runtime_warning=str(data.get("runtimeWarning") or ""),
        )


def _to_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _port_from_url(value: str) -> int:
    if not value:
        return 0
    parsed = urlparse(value)
    return parsed.port or 0
