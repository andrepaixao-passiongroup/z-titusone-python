"""SDK oficial do Z·TitusOne — API de WhatsApp compatível com a Z-API.

Documentação: https://z.titusone.pt/docs
"""

from ._http import DEFAULT_BASE_URL, VERSION
from .client import ZTitus
from .errors import (
    WebhookVerificationError,
    ZTitusApiError,
    ZTitusConnectionError,
    ZTitusError,
    ZTitusTimeoutError,
)
from .integrator import ZTitusIntegrator
from .types import (
    ConnectedCallback,
    DeliveryCallback,
    DisconnectedCallback,
    MessageStatusCallback,
    ReceivedCallback,
    WebhookEvent,
)
from .webhooks import (
    DELIVERY_HEADER,
    EVENT_HEADER,
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    compute_signature,
    parse_webhook,
    verify_webhook,
)

__version__ = VERSION

__all__ = [
    "ZTitus",
    "ZTitusIntegrator",
    "ZTitusError",
    "ZTitusApiError",
    "ZTitusTimeoutError",
    "ZTitusConnectionError",
    "WebhookVerificationError",
    "verify_webhook",
    "parse_webhook",
    "compute_signature",
    "SIGNATURE_HEADER",
    "TIMESTAMP_HEADER",
    "EVENT_HEADER",
    "DELIVERY_HEADER",
    "ReceivedCallback",
    "DeliveryCallback",
    "MessageStatusCallback",
    "ConnectedCallback",
    "DisconnectedCallback",
    "WebhookEvent",
    "DEFAULT_BASE_URL",
    "VERSION",
    "__version__",
]
