"""Transporte HTTP comum ao cliente da instância e ao cliente de integrador."""

from __future__ import annotations

import json
import random
import time
from email.utils import parsedate_to_datetime
from typing import Any, Dict, Mapping, Optional, Union

import httpx

from .errors import ZTitusApiError, ZTitusConnectionError, ZTitusTimeoutError

VERSION = "0.1.0"
DEFAULT_BASE_URL = "https://z.titusone.pt"

QueryValue = Union[str, int, float, bool, None]
Query = Mapping[str, QueryValue]

_IDEMPOTENT = {"GET", "HEAD", "PUT", "DELETE", "OPTIONS"}
_MAX_DELAY = 8.0


class HttpTransport:
    def __init__(
        self,
        auth_headers: Dict[str, str],
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 2,
        retry_base_delay: float = 0.5,
        headers: Optional[Dict[str, str]] = None,
        http_client: Optional[httpx.Client] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.retry_base_delay = retry_base_delay
        self._headers = {
            "Accept": "application/json",
            "User-Agent": f"ztitusone-python/{VERSION}",
            **(headers or {}),
            **auth_headers,
        }
        self._own_client = http_client is None
        self._client = http_client or httpx.Client(transport=transport)
        self._sleep = time.sleep

    def close(self) -> None:
        if self._own_client:
            self._client.close()

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        query: Optional[Query] = None,
        *,
        timeout: Optional[float] = None,
        retry: Optional[bool] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        m = method.upper()
        url = self.base_url + (path if path.startswith("/") else "/" + path)
        params = _encode_query(query)
        req_headers = {**self._headers, **(headers or {})}
        content: Optional[bytes] = None
        if body is not None:
            req_headers["Content-Type"] = "application/json"
            content = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        can_retry = retry if retry is not None else m in _IDEMPOTENT
        attempts = self.max_retries + 1 if can_retry else 1
        t = self.timeout if timeout is None else timeout

        attempt = 0
        while True:
            last = attempt >= attempts - 1
            try:
                res = self._client.request(m, url, params=params, headers=req_headers, content=content, timeout=t)
            except httpx.TimeoutException as exc:
                if last:
                    raise ZTitusTimeoutError(m, path, t) from exc
                self._sleep(self._backoff(attempt))
                attempt += 1
                continue
            except httpx.TransportError as exc:
                if last:
                    raise ZTitusConnectionError(m, path, exc) from exc
                self._sleep(self._backoff(attempt))
                attempt += 1
                continue

            parsed = _parse_body(res.text)
            if res.is_success:
                return parsed

            retryable = res.status_code == 429 or (res.status_code >= 500 and res.status_code != 501)
            if retryable and not last:
                self._sleep(self._backoff(attempt, res.headers.get("retry-after")))
                attempt += 1
                continue

            obj = parsed if isinstance(parsed, dict) else {}
            err = obj.get("error") if isinstance(obj.get("error"), str) else obj.get("message")
            code = obj.get("code")
            raise ZTitusApiError(
                status=res.status_code,
                error=err if isinstance(err, str) else None,
                code=code if isinstance(code, str) else None,
                body=parsed,
                method=m,
                route=path,
                headers=dict(res.headers),
            )

    def _backoff(self, attempt: int, retry_after: Optional[str] = None) -> float:
        if retry_after:
            try:
                return min(max(0.0, float(retry_after)), _MAX_DELAY)
            except ValueError:
                try:
                    dt = parsedate_to_datetime(retry_after)
                    return min(max(0.0, dt.timestamp() - time.time()), _MAX_DELAY)
                except (TypeError, ValueError):
                    pass
        base = self.retry_base_delay * (2 ** attempt)
        return min(base + random.random() * self.retry_base_delay * 0.25, _MAX_DELAY)


def _encode_query(query: Optional[Query]) -> Optional[Dict[str, str]]:
    if not query:
        return None
    out: Dict[str, str] = {}
    for k, v in query.items():
        if v is None:
            continue
        if isinstance(v, bool):
            out[k] = "true" if v else "false"
        else:
            out[k] = str(v)
    return out


def _parse_body(text: str) -> Any:
    if text == "":
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text
