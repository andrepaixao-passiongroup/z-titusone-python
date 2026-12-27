"""Erros tipados do SDK."""

from __future__ import annotations

from typing import Any, Dict, Optional


class ZTitusError(Exception):
    """Base de todos os erros do SDK."""


class ZTitusApiError(ZTitusError):
    """A API respondeu com um código HTTP fora de 2xx."""

    def __init__(
        self,
        *,
        status: int,
        error: Optional[str],
        code: Optional[str],
        body: Any,
        method: str,
        route: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.status = status
        """Código HTTP (400, 401, 402, 403, 404, 405, 415, 429, 5xx, 501…)."""
        self.error = error
        """Texto do campo ``error`` da resposta, quando existe."""
        self.code = code
        """Código estável do campo ``code`` (ex.: nas rotas 501 «Não disponível»), quando existe."""
        self.body = body
        """Corpo da resposta já interpretado (JSON) ou o texto cru."""
        self.method = method
        self.route = route
        self.headers = headers or {}
        detail = error or (body[:200] if isinstance(body, str) else "")
        msg = f"Z·TitusOne {method} {route} → HTTP {status}"
        if code:
            msg += f" [{code}]"
        if detail:
            msg += f": {detail}"
        super().__init__(msg)


class ZTitusTimeoutError(ZTitusError):
    """O pedido excedeu o tempo limite configurado."""

    def __init__(self, method: str, route: str, timeout: float) -> None:
        self.timeout = timeout
        super().__init__(f"Z·TitusOne {method} {route}: sem resposta em {timeout} s")


class ZTitusConnectionError(ZTitusError):
    """Falha de rede (DNS, ligação recusada, TLS…)."""

    def __init__(self, method: str, route: str, cause: BaseException) -> None:
        self.cause = cause
        super().__init__(f"Z·TitusOne {method} {route}: falha de ligação ({cause})")


class WebhookVerificationError(ZTitusError):
    """A assinatura de um webhook é inválida, está em falta ou fora da janela de tempo."""
