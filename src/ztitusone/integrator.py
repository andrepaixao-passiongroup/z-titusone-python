"""Cliente de parceiro/integrador (cabeçalho ``Authorization: Bearer ztp_…``)."""

from __future__ import annotations

from typing import Any, Dict, Iterable, Optional, cast
from urllib.parse import quote

import httpx

from ._http import DEFAULT_BASE_URL, HttpTransport, Query
from .types import BatchDeleteResult, CreatedInstance, InstanceList


def _seg(v: str) -> str:
    return quote(str(v), safe="")


class ZTitusIntegrator:
    """Cria, lista e apaga instâncias por API, com o token de integrador da conta."""

    def __init__(
        self,
        integrator_token: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 2,
        retry_base_delay: float = 0.5,
        headers: Optional[Dict[str, str]] = None,
        http_client: Optional[httpx.Client] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        if not integrator_token:
            raise ValueError("ZTitusIntegrator: integrator_token é obrigatório")
        self._http = HttpTransport(
            {"Authorization": f"Bearer {integrator_token}"},
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            retry_base_delay=retry_base_delay,
            headers=headers,
            http_client=http_client,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "ZTitusIntegrator":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        query: Optional[Query] = None,
        *,
        timeout: Optional[float] = None,
        retry: Optional[bool] = None,
    ) -> Any:
        """Chama qualquer rota com o token de integrador. ``path`` é absoluto, ex.: ``"/instances"``."""
        return self._http.request(method, path, body, query, timeout=timeout, retry=retry)

    def list_instances(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        query: Optional[str] = None,
        middleware: Optional[str] = None,
    ) -> InstanceList:
        return cast(
            InstanceList,
            self.request(
                "GET",
                "/instances",
                query={"page": page, "pageSize": page_size, "query": query, "middleware": middleware},
            ),
        )

    def create_instance(self, name: str, **options: Any) -> CreatedInstance:
        """Cria uma instância. As opções usam os nomes da API (ex.: ``receivedCallbackUrl="https://…"``)."""
        if not name:
            raise ValueError("create_instance: name é obrigatório")
        return cast(CreatedInstance, self.request("POST", "/instances/integrator/on-demand", {"name": name, **options}))

    def delete_instance(self, instance_id: str, instance_token: str) -> Any:
        """Apaga uma instância (precisa do ID e do token da instância)."""
        return self.request(
            "DELETE", f"/instances/{_seg(instance_id)}/token/{_seg(instance_token)}/integrator/on-demand/delete"
        )

    def delete_instances(self, instances: Iterable[Dict[str, str]]) -> BatchDeleteResult:
        """Apaga até 100 instâncias num só pedido: ``[{"id": "...", "token": "..."}]``."""
        return cast(
            BatchDeleteResult,
            self.request("POST", "/instances/integrator/on-demand/batch-delete", {"instances": list(instances)}),
        )
