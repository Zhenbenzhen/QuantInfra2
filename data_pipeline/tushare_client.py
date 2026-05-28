from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any
from urllib import request
import json


@dataclass(frozen=True)
class TushareSettings:
    token_env: str = "TUSHARE_TOKEN"

    @property
    def token(self) -> str:
        token = "0450047eddbcb4e79eb8799cfa38e7187c37818c43b7d498436f2d79"
        if not token:
            raise RuntimeError(f"Missing required environment variable: {self.token_env}")
        return token


def build_tushare_settings() -> TushareSettings:
    """Return settings only; real API calls are added after credentials are configured."""

    return TushareSettings()


class TushareHttpClient:
    """Minimal Tushare Pro HTTP client that never persists credentials."""

    def __init__(self, token: str, endpoint: str = "https://api.tushare.pro", timeout: int = 30) -> None:
        if not token:
            raise ValueError("token must not be empty")
        self._token = token
        self.endpoint = endpoint
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> "TushareHttpClient":
        return cls(build_tushare_settings().token)

    def query(
        self,
        api_name: str,
        params: dict[str, Any] | None = None,
        fields: list[str] | str | None = None,
        retries: int = 3,
        sleep_seconds: float = 0.5,
    ) -> list[dict[str, Any]]:
        fields_text = ",".join(fields) if isinstance(fields, list) else fields or ""
        payload = {
            "api_name": api_name,
            "token": self._token,
            "params": params or {},
            "fields": fields_text,
        }
        body = json.dumps(payload).encode("utf-8")
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                req = request.Request(
                    self.endpoint,
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with request.urlopen(req, timeout=self.timeout) as response:
                    result = json.loads(response.read().decode("utf-8"))
                code = int(result.get("code", -1))
                if code != 0:
                    message = str(result.get("msg", "unknown Tushare error"))
                    if code in {2002, 2010, 2011}:
                        raise RuntimeError(f"Tushare permission or quota error for {api_name}: {message}")
                    raise RuntimeError(f"Tushare error for {api_name}: {message}")
                data = result.get("data") or {}
                response_fields = data.get("fields") or []
                items = data.get("items") or []
                return [dict(zip(response_fields, item, strict=False)) for item in items]
            except Exception as exc:
                last_error = exc
                if attempt == retries:
                    break
                time.sleep(sleep_seconds * attempt)
        raise RuntimeError(f"Tushare query failed after {retries} attempts: {api_name}") from last_error
