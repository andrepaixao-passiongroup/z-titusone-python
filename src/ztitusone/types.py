"""Tipos das respostas e dos eventos de webhook (TypedDict, só para o verificador de tipos)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict, Union


# --------------------------------------------------------------------------- respostas


class SendResult(TypedDict, total=False):
    zaapId: str
    messageId: str
    id: str


class StatusResult(TypedDict, total=False):
    connected: bool
    smartphoneConnected: bool
    error: str


class ValueResult(TypedDict, total=False):
    value: bool


class PhoneExistsResult(TypedDict, total=False):
    exists: bool
    phone: str
    lid: Optional[str]


class Chat(TypedDict, total=False):
    phone: str
    name: str
    isGroup: bool
    unread: str
    messagesUnread: Union[int, str]
    lastMessageTime: str
    archived: str
    pinned: str
    isMuted: str


class Contact(TypedDict, total=False):
    phone: str
    name: str
    short: str
    notify: str
    vname: str


class CreateGroupResult(TypedDict, total=False):
    phone: str
    phonesNotAdded: List[str]
    invitationLink: str


class QueueResult(TypedDict, total=False):
    messages: List[Dict[str, Any]]


class Instance(TypedDict, total=False):
    id: str
    token: str
    name: str
    due: int
    created: str
    middleware: str
    paymentStatus: str
    phoneConnected: bool
    whatsappConnected: bool


class InstanceList(TypedDict, total=False):
    total: int
    totalPage: int
    pageSize: int
    page: int
    content: List[Instance]


class CreatedInstance(TypedDict, total=False):
    id: str
    token: str
    due: int


class BatchDeleteResult(TypedDict, total=False):
    total: int
    deleted: int
    rejected: int
    results: List[Dict[str, Any]]


class Button(TypedDict, total=False):
    label: str
    id: str


class Option(TypedDict, total=False):
    title: str
    description: str
    id: str


# --------------------------------------------------------------------------- eventos


class ReceivedCallback(TypedDict, total=False):
    type: str  # "ReceivedCallback"
    instanceId: str
    momment: int
    phone: str
    messageId: str
    fromMe: bool
    isGroup: bool
    isNewsletter: bool
    isEdit: bool
    isStatusReply: bool
    broadcast: bool
    status: str
    connectedPhone: str
    chatName: str
    senderName: str
    senderPhoto: str
    senderLid: str
    participantPhone: Optional[str]
    participantLid: Optional[str]
    photo: str
    text: Dict[str, Any]
    image: Dict[str, Any]
    audio: Dict[str, Any]
    video: Dict[str, Any]
    document: Dict[str, Any]
    sticker: Dict[str, Any]
    location: Dict[str, Any]
    contact: Dict[str, Any]
    reaction: Dict[str, Any]
    buttonsResponseMessage: Dict[str, Any]
    listResponseMessage: Dict[str, Any]


class DeliveryCallback(TypedDict, total=False):
    type: str  # "DeliveryCallback"
    instanceId: str
    momment: int
    phone: str
    zaapId: str
    messageId: str
    error: str  # só quando o envio falhou


class MessageStatusCallback(TypedDict, total=False):
    type: str  # "MessageStatusCallback"
    instanceId: str
    momment: int
    status: str  # SENT, RECEIVED, READ, READ_BY_ME, PLAYED
    ids: List[str]
    phone: str
    phoneDevice: int
    isGroup: bool


class ConnectedCallback(TypedDict, total=False):
    type: str  # "ConnectedCallback"
    instanceId: str
    momment: int
    connected: bool
    phone: str


class DisconnectedCallback(TypedDict, total=False):
    type: str  # "DisconnectedCallback"
    instanceId: str
    momment: int
    disconnected: bool
    error: str


WebhookEvent = Union[
    ReceivedCallback,
    DeliveryCallback,
    MessageStatusCallback,
    ConnectedCallback,
    DisconnectedCallback,
    Dict[str, Any],
]
