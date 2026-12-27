"""Verificação de webhooks com o vetor de teste comum aos três SDKs (confirmado com openssl)."""

from __future__ import annotations

import pytest

from ztitusone import WebhookVerificationError, compute_signature, parse_webhook, verify_webhook

SECRET = "whsec_teste_ztitus"
TS = "1767225600"
BODY = '{"type":"ReceivedCallback","instanceId":"INST123","phone":"351912345678","fromMe":false,"momment":1767225600000,"text":{"message":"Olá, mundo! €"}}'
SIG = "sha256=6edc5ab2f54a812334aa36bfbe222409640d0b07b0a0f054f48e0e672436ace1"
NOW = 1767225600 + 60
HEADERS = {"X-ZTitus-Signature": SIG, "X-ZTitus-Timestamp": TS, "X-ZTitus-Event": "ReceivedCallback"}


def test_compute_signature_vetor() -> None:
    assert compute_signature(BODY, TS, SECRET) == SIG
    assert compute_signature(BODY.encode("utf-8"), int(TS), SECRET) == SIG


def test_valido_em_varios_formatos() -> None:
    assert verify_webhook(BODY, HEADERS, SECRET, now=NOW)
    assert verify_webhook(BODY.encode("utf-8"), HEADERS, SECRET, now=NOW)
    assert verify_webhook(bytearray(BODY.encode("utf-8")), HEADERS, SECRET, now=NOW)
    lower = {"x-ztitus-signature": SIG, "x-ztitus-timestamp": TS}
    assert verify_webhook(BODY, lower, SECRET, now=NOW)
    assert verify_webhook(BODY, list(lower.items()), SECRET, now=NOW)
    meta = {"HTTP_X_ZTITUS_SIGNATURE": SIG, "HTTP_X_ZTITUS_TIMESTAMP": TS}  # Django request.META / WSGI
    assert verify_webhook(BODY, meta, SECRET, now=NOW)


def test_recusas() -> None:
    assert not verify_webhook(BODY.replace("Olá", "Ola"), HEADERS, SECRET, now=NOW)
    assert not verify_webhook(BODY, HEADERS, "outro", now=NOW)
    assert not verify_webhook(BODY, {"X-ZTitus-Timestamp": TS}, SECRET, now=NOW)
    assert not verify_webhook(BODY, {**HEADERS, "X-ZTitus-Signature": "sha256=abc"}, SECRET, now=NOW)
    assert not verify_webhook(BODY, {**HEADERS, "X-ZTitus-Timestamp": "abc"}, SECRET, now=NOW)
    assert not verify_webhook(BODY, HEADERS, "", now=NOW)


def test_janela_de_5_minutos() -> None:
    assert verify_webhook(BODY, HEADERS, SECRET, now=1767225600 + 300)
    assert not verify_webhook(BODY, HEADERS, SECRET, now=1767225600 + 301)
    assert not verify_webhook(BODY, HEADERS, SECRET, now=1767225600 - 301)
    assert verify_webhook(BODY, HEADERS, SECRET, now=1767225600 + 1000, tolerance=2000)


def test_parse_webhook() -> None:
    ev = parse_webhook(BODY, HEADERS, SECRET, now=NOW)
    assert ev["type"] == "ReceivedCallback"
    assert ev["text"]["message"] == "Olá, mundo! €"
    with pytest.raises(WebhookVerificationError):
        parse_webhook(BODY, HEADERS, "errado", now=NOW)
