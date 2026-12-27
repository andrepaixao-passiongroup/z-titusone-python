"""Cliente de uma instância do Z·TitusOne."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Union, cast
from urllib.parse import quote

import httpx

from ._http import DEFAULT_BASE_URL, HttpTransport, Query
from .types import (
    Button,
    Chat,
    Contact,
    CreateGroupResult,
    Option,
    PhoneExistsResult,
    QueueResult,
    SendResult,
    StatusResult,
    ValueResult,
)


def _seg(v: str) -> str:
    return quote(str(v), safe="")


def _compact(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


class ZTitus:
    """Cliente de uma instância.

    >>> zt = ZTitus(instance_id="...", token="...", client_token="...")
    >>> zt.send_text("351912345678", "Olá!")

    As opções extra de cada envio que não têm argumento próprio passam-se em
    ``**extra``, com o nome da API (ex.: ``editMessageId="..."``).
    """

    def __init__(
        self,
        instance_id: str,
        token: str,
        client_token: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 2,
        retry_base_delay: float = 0.5,
        headers: Optional[Dict[str, str]] = None,
        http_client: Optional[httpx.Client] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        """
        :param instance_id: ID da instância (painel › Dados da instância)
        :param token: token da instância
        :param client_token: Client-Token da instância
        :param timeout: tempo limite de cada tentativa, em segundos
        :param max_retries: novas tentativas em 429/5xx/falhas de rede, só em GET, PUT e DELETE
            (um POST de envio nunca se repete)
        """
        if not instance_id or not token or not client_token:
            raise ValueError("ZTitus: instance_id, token e client_token são obrigatórios")
        self.instance_id = instance_id
        self._http = HttpTransport(
            {"Client-Token": client_token},
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            retry_base_delay=retry_base_delay,
            headers=headers,
            http_client=http_client,
            transport=transport,
        )
        self._prefix = f"/instances/{_seg(instance_id)}/token/{_seg(token)}"

    # ------------------------------------------------------------------ geral

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "ZTitus":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def request(
        self,
        method: str,
        route: str,
        body: Any = None,
        query: Optional[Query] = None,
        *,
        timeout: Optional[float] = None,
        retry: Optional[bool] = None,
    ) -> Any:
        """Chama qualquer rota da instância (as 216 da referência em https://z.titusone.pt/docs).

        ``route`` é o que vem depois de ``/instances/{id}/token/{token}/``, ex.: ``"send-poll"``.
        """
        return self._http.request(
            method, f"{self._prefix}/{route.lstrip('/')}", body, query, timeout=timeout, retry=retry
        )

    def _send(self, route: str, body: Dict[str, Any]) -> SendResult:
        return cast(SendResult, self.request("POST", route, _compact(body)))

    # ------------------------------------------------------------------ instância

    def status(self) -> StatusResult:
        """Estado da ligação ao WhatsApp."""
        return cast(StatusResult, self.request("GET", "status"))

    # ------------------------------------------------------------------ mensagens

    def send_text(
        self,
        phone: str,
        message: str,
        *,
        delay_message: Optional[float] = None,
        delay_typing: Optional[float] = None,
        edit_message_id: Optional[str] = None,
        **extra: Any,
    ) -> SendResult:
        return self._send(
            "send-text",
            {
                "phone": phone,
                "message": message,
                "delayMessage": delay_message,
                "delayTyping": delay_typing,
                "editMessageId": edit_message_id,
                **extra,
            },
        )

    def send_image(
        self,
        phone: str,
        image: str,
        *,
        caption: Optional[str] = None,
        message_id: Optional[str] = None,
        delay_message: Optional[float] = None,
        view_once: Optional[bool] = None,
        **extra: Any,
    ) -> SendResult:
        """``image``: URL ou Base64 (``data:image/png;base64,…``)."""
        return self._send(
            "send-image",
            {
                "phone": phone,
                "image": image,
                "caption": caption,
                "messageId": message_id,
                "delayMessage": delay_message,
                "viewOnce": view_once,
                **extra,
            },
        )

    def send_document(
        self,
        phone: str,
        document: str,
        extension: str,
        *,
        file_name: Optional[str] = None,
        caption: Optional[str] = None,
        message_id: Optional[str] = None,
        delay_message: Optional[float] = None,
        **extra: Any,
    ) -> SendResult:
        """``document``: URL ou Base64. ``extension``: a extensão do ficheiro (ex.: ``"pdf"``), que vai no caminho."""
        ext = extension.lstrip(".")
        if not ext:
            raise ValueError('send_document: a extensão é obrigatória (ex.: "pdf")')
        return self._send(
            f"send-document/{_seg(ext)}",
            {
                "phone": phone,
                "document": document,
                "fileName": file_name,
                "caption": caption,
                "messageId": message_id,
                "delayMessage": delay_message,
                **extra,
            },
        )

    def send_audio(
        self,
        phone: str,
        audio: str,
        *,
        delay_message: Optional[float] = None,
        delay_typing: Optional[float] = None,
        view_once: Optional[bool] = None,
        waveform: Optional[bool] = None,
        **extra: Any,
    ) -> SendResult:
        return self._send(
            "send-audio",
            {
                "phone": phone,
                "audio": audio,
                "delayMessage": delay_message,
                "delayTyping": delay_typing,
                "viewOnce": view_once,
                "waveform": waveform,
                **extra,
            },
        )

    def send_video(
        self,
        phone: str,
        video: str,
        *,
        caption: Optional[str] = None,
        message_id: Optional[str] = None,
        delay_message: Optional[float] = None,
        view_once: Optional[bool] = None,
        **extra: Any,
    ) -> SendResult:
        return self._send(
            "send-video",
            {
                "phone": phone,
                "video": video,
                "caption": caption,
                "messageId": message_id,
                "delayMessage": delay_message,
                "viewOnce": view_once,
                **extra,
            },
        )

    def send_location(
        self,
        phone: str,
        *,
        title: str,
        address: str,
        latitude: Union[str, float],
        longitude: Union[str, float],
        message_id: Optional[str] = None,
        delay_message: Optional[float] = None,
        **extra: Any,
    ) -> SendResult:
        return self._send(
            "send-location",
            {
                "phone": phone,
                "title": title,
                "address": address,
                "latitude": str(latitude),
                "longitude": str(longitude),
                "messageId": message_id,
                "delayMessage": delay_message,
                **extra,
            },
        )

    def send_link(
        self,
        phone: str,
        *,
        message: str,
        image: str,
        link_url: str,
        title: str,
        link_description: str,
        link_type: Optional[str] = None,
        message_id: Optional[str] = None,
        delay_message: Optional[float] = None,
        delay_typing: Optional[float] = None,
        **extra: Any,
    ) -> SendResult:
        """Link com pré-visualização. ``message`` tem de terminar com o mesmo endereço de ``link_url``."""
        return self._send(
            "send-link",
            {
                "phone": phone,
                "message": message,
                "image": image,
                "linkUrl": link_url,
                "title": title,
                "linkDescription": link_description,
                "linkType": link_type,
                "messageId": message_id,
                "delayMessage": delay_message,
                "delayTyping": delay_typing,
                **extra,
            },
        )

    def send_button_list(
        self,
        phone: str,
        message: str,
        buttons: Sequence[Union[Button, Dict[str, Any]]],
        *,
        image: Optional[str] = None,
        delay_message: Optional[float] = None,
        **extra: Any,
    ) -> SendResult:
        """Botões de resposta rápida, ex.: ``[{"id": "1", "label": "Sim"}]`` (imagem opcional)."""
        button_list: Dict[str, Any] = {"buttons": list(buttons)}
        if image is not None:
            button_list["image"] = image
        return self._send(
            "send-button-list",
            {"phone": phone, "message": message, "buttonList": button_list, "delayMessage": delay_message, **extra},
        )

    def send_option_list(
        self,
        phone: str,
        message: str,
        *,
        title: str,
        button_label: str,
        options: Sequence[Union[Option, Dict[str, Any]]],
        delay_message: Optional[float] = None,
        **extra: Any,
    ) -> SendResult:
        return self._send(
            "send-option-list",
            {
                "phone": phone,
                "message": message,
                "optionList": {"title": title, "buttonLabel": button_label, "options": list(options)},
                "delayMessage": delay_message,
                **extra,
            },
        )

    def send_reaction(
        self, phone: str, message_id: str, reaction: str, *, delay_message: Optional[float] = None
    ) -> SendResult:
        return self._send(
            "send-reaction",
            {"phone": phone, "messageId": message_id, "reaction": reaction, "delayMessage": delay_message},
        )

    def delete_message(
        self, phone: str, message_id: str, owner: bool, *, delete_for_me: Optional[bool] = None
    ) -> ValueResult:
        """Apaga uma mensagem. ``owner``: ``True`` se foi enviada por esta instância."""
        return cast(
            ValueResult,
            self.request(
                "DELETE",
                "messages",
                query={"messageId": message_id, "phone": phone, "owner": owner, "deleteForMe": delete_for_me},
            ),
        )

    # ------------------------------------------------------------------ contactos e conversas

    def phone_exists(self, phone: str) -> PhoneExistsResult:
        """Indica se o número tem WhatsApp."""
        res = self.request("GET", f"phone-exists/{_seg(phone)}")
        if isinstance(res, list):
            return cast(PhoneExistsResult, res[0] if res else {"exists": False, "phone": phone})
        return cast(PhoneExistsResult, res)

    def chats(self, *, page: int = 1, page_size: int = 20) -> List[Chat]:
        return cast(List[Chat], self.request("GET", "chats", query={"page": page, "pageSize": page_size}))

    def contacts(self, *, page: int = 1, page_size: int = 20) -> List[Contact]:
        return cast(List[Contact], self.request("GET", "contacts", query={"page": page, "pageSize": page_size}))

    # ------------------------------------------------------------------ grupos

    def groups(self, *, page: int = 1, page_size: int = 20) -> List[Chat]:
        return cast(List[Chat], self.request("GET", "groups", query={"page": page, "pageSize": page_size}))

    def create_group(self, group_name: str, phones: Sequence[str], *, auto_invite: bool = True) -> CreateGroupResult:
        return cast(
            CreateGroupResult,
            self.request(
                "POST", "create-group", {"groupName": group_name, "phones": list(phones), "autoInvite": auto_invite}
            ),
        )

    # ------------------------------------------------------------------ webhooks e fila

    def set_webhooks(self, url: str, *, notify_sent_by_me: Optional[bool] = None) -> ValueResult:
        """Aponta todos os webhooks da instância para o mesmo URL (PUT /update-every-webhooks)."""
        return cast(
            ValueResult,
            self.request("PUT", "update-every-webhooks", _compact({"value": url, "notifySentByMe": notify_sent_by_me})),
        )

    def queue(self, *, page: int = 1, page_size: int = 20) -> QueueResult:
        """Mensagens à espera na fila da instância."""
        return cast(QueueResult, self.request("GET", "queue", query={"page": page, "pageSize": page_size}))
