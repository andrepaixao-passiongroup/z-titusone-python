"""Verificação dos webhooks assinados do Z·TitusOne.

Cada entrega com segredo leva ``X-ZTitus-Timestamp`` e
``X-ZTitus-Signature: sha256=<hex HMAC-SHA256 de "<timestamp>.<corpo cru>">``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Iterable, Mapping, Optional, Tuple, Union, cast

from .errors import WebhookVerificationError
from .types import WebhookEvent

SIGNATURE_HEADER = "X-ZTitus-Signature"
TIMESTAMP_HEADER = "X-ZTitus-Timestamp"
EVENT_HEADER = "X-ZTitus-Event"
DELIVERY_HEADER = "X-ZTitus-Delivery"

RawBody = Union[str, bytes, bytearray, memoryview]
HeadersLike = Union[Mapping[str, Any], Iterable[Tuple[str, str]]]


def _to_bytes(raw: RawBody) -> bytes:
    if isinstance(raw, str):
        return raw.encode("utf-8")
    return bytes(raw)


def _get_header(headers: HeadersLike, name: str) -> Optional[str]:
    wanted = name.lower()
    # Mapeamentos (dict, werkzeug/Flask Headers, Django request.headers, httpx/Starlette Headers…)
    if hasattr(headers, "items"):
        items: Iterable[Tuple[Any, Any]] = cast(Mapping[str, Any], headers).items()
    else:
        items = headers
    for k, v in items:
        if str(k).lower() == wanted:
            if isinstance(v, (list, tuple)):
                v = v[0] if v else None
            if isinstance(v, bytes):
                v = v.decode("latin-1")
            return None if v is None else str(v)
    # WSGI/Django META: HTTP_X_ZTITUS_SIGNATURE
    if hasattr(headers, "get"):
        meta = "HTTP_" + wanted.upper().replace("-", "_")
        v = cast(Mapping[str, Any], headers).get(meta)
        if v is not None:
            return str(v)
    return None


def compute_signature(raw_body: RawBody, timestamp: Union[str, int], secret: str) -> str:
    """Calcula a assinatura ``sha256=<hex>`` de um corpo, tal como o Z·TitusOne a envia."""
    mac = hmac.new(secret.encode("utf-8"), f"{timestamp}.".encode("utf-8"), hashlib.sha256)
    mac.update(_to_bytes(raw_body))
    return "sha256=" + mac.hexdigest()


def _check(raw_body: RawBody, headers: HeadersLike, secret: str, tolerance: int, now: Optional[float]) -> None:
    if not secret:
        raise WebhookVerificationError("Falta o segredo do webhook")
    signature = (_get_header(headers, SIGNATURE_HEADER) or "").strip()
    timestamp = (_get_header(headers, TIMESTAMP_HEADER) or "").strip()
    if not signature:
        raise WebhookVerificationError("Falta o cabeçalho X-ZTitus-Signature")
    if not timestamp.isdigit():
        raise WebhookVerificationError("X-ZTitus-Timestamp em falta ou inválido")
    ts = int(timestamp)
    if ts > 10**12:  # tolera milissegundos
        ts //= 1000
    current = time.time() if now is None else now
    if abs(current - ts) > tolerance:
        raise WebhookVerificationError("X-ZTitus-Timestamp fora da janela permitida")
    expected = compute_signature(raw_body, timestamp, secret)
    if not hmac.compare_digest(expected.encode("utf-8"), signature.lower().encode("utf-8")):
        raise WebhookVerificationError("Assinatura do webhook inválida")


def verify_webhook(
    raw_body: RawBody,
    headers: HeadersLike,
    secret: str,
    *,
    tolerance: int = 300,
    now: Optional[float] = None,
) -> bool:
    """Confirma que um webhook partiu do Z·TitusOne.

    :param raw_body: o corpo **tal como chegou** (bytes ou str), antes de o converter de JSON
    :param headers: os cabeçalhos do pedido (dict, Headers do Flask/Starlette/Django…)
    :param secret: o segredo definido no painel › Webhooks
    :param tolerance: janela aceite, em segundos (por omissão 300 = 5 minutos)
    :return: ``True`` se a assinatura for válida e o timestamp estiver dentro da janela
    """
    try:
        _check(raw_body, headers, secret, tolerance, now)
        return True
    except WebhookVerificationError:
        return False


def parse_webhook(
    raw_body: RawBody,
    headers: HeadersLike,
    secret: str,
    *,
    tolerance: int = 300,
    now: Optional[float] = None,
) -> WebhookEvent:
    """Verifica a assinatura e devolve o evento (dict). Lança ``WebhookVerificationError`` se for inválida."""
    _check(raw_body, headers, secret, tolerance, now)
    try:
        return cast(WebhookEvent, json.loads(_to_bytes(raw_body).decode("utf-8")))
    except ValueError as exc:
        raise WebhookVerificationError("O corpo do webhook não é JSON válido") from exc
