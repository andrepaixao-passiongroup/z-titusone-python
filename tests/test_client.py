"""Testes do cliente: nunca tocam na API real (httpx.MockTransport e um servidor local em 127.0.0.1)."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from ztitusone import (
    ZTitus,
    ZTitusApiError,
    ZTitusConnectionError,
    ZTitusError,
    ZTitusIntegrator,
    ZTitusTimeoutError,
)

PREFIX = "/instances/INST123/token/TOK456"


class Recorder:
    """Transporte falso: grava cada pedido e devolve as respostas da fila (ou 200 {})."""

    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        self.responses: List[httpx.Response] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.responses:
            return self.responses.pop(0)
        return httpx.Response(200, json={})

    def push(self, status: int = 200, json_body: Any = None, text: Optional[str] = None, headers: Optional[Dict[str, str]] = None) -> None:
        if text is not None:
            self.responses.append(httpx.Response(status, text=text, headers=headers))
        else:
            self.responses.append(httpx.Response(status, json=json_body if json_body is not None else {}, headers=headers))

    def body(self, i: int) -> Any:
        raw = self.requests[i].content
        return json.loads(raw) if raw else None

    def path(self, i: int) -> str:
        u = self.requests[i].url
        return u.raw_path.decode().replace(PREFIX, "")


@pytest.fixture
def rec() -> Recorder:
    return Recorder()


@pytest.fixture
def zt(rec: Recorder) -> ZTitus:
    client = ZTitus("INST123", "TOK456", "CT789", base_url="https://teste.local", transport=httpx.MockTransport(rec))
    client._http._sleep = lambda s: None  # sem esperas nos testes
    return client


def test_status_url_e_cabecalhos(zt: ZTitus, rec: Recorder) -> None:
    rec.push(json_body={"connected": True})
    assert zt.status() == {"connected": True}
    r = rec.requests[0]
    assert r.method == "GET"
    assert str(r.url) == f"https://teste.local{PREFIX}/status"
    assert r.headers["Client-Token"] == "CT789"
    assert r.headers["Accept"] == "application/json"
    assert r.headers["User-Agent"].startswith("ztitusone-python/")
    assert "Content-Type" not in r.headers
    assert r.content == b""


def test_send_text_corpo_json(zt: ZTitus, rec: Recorder) -> None:
    rec.push(json_body={"zaapId": "Z1", "messageId": "M1", "id": "M1"})
    res = zt.send_text("351912345678", "Olá €", delay_message=2)
    assert res["messageId"] == "M1"
    r = rec.requests[0]
    assert r.method == "POST"
    assert r.url.path == f"{PREFIX}/send-text"
    assert r.headers["Content-Type"] == "application/json"
    assert rec.body(0) == {"phone": "351912345678", "message": "Olá €", "delayMessage": 2}


def test_envios_variados(zt: ZTitus, rec: Recorder) -> None:
    p = "351900000001"
    zt.send_image(p, "https://x/y.png", caption="c")
    zt.send_document(p, "https://x/f.pdf", ".pdf", file_name="f.pdf")
    zt.send_audio(p, "https://x/a.ogg")
    zt.send_video(p, "https://x/v.mp4", caption="v")
    zt.send_location(p, title="Sede", address="Rua 1", latitude=41.1, longitude=-8.6)
    zt.send_link(p, message="Veja https://z.titusone.pt", image="https://x/i.png", link_url="https://z.titusone.pt", title="Z", link_description="API")
    zt.send_button_list(p, "Escolha", [{"id": "1", "label": "Sim"}], image="https://x/b.png")
    zt.send_option_list(p, "Escolha", title="T", button_label="Abrir", options=[{"id": "a", "title": "A"}])
    zt.send_reaction(p, "MSG1", "👍")
    zt.send_text(p, "editado", editMessageId="OLD")  # opção extra com o nome da API

    got = [(r.method, rec.path(i), rec.body(i)) for i, r in enumerate(rec.requests)]
    assert got == [
        ("POST", "/send-image", {"phone": p, "image": "https://x/y.png", "caption": "c"}),
        ("POST", "/send-document/pdf", {"phone": p, "document": "https://x/f.pdf", "fileName": "f.pdf"}),
        ("POST", "/send-audio", {"phone": p, "audio": "https://x/a.ogg"}),
        ("POST", "/send-video", {"phone": p, "video": "https://x/v.mp4", "caption": "v"}),
        ("POST", "/send-location", {"phone": p, "title": "Sede", "address": "Rua 1", "latitude": "41.1", "longitude": "-8.6"}),
        ("POST", "/send-link", {"phone": p, "message": "Veja https://z.titusone.pt", "image": "https://x/i.png", "linkUrl": "https://z.titusone.pt", "title": "Z", "linkDescription": "API"}),
        ("POST", "/send-button-list", {"phone": p, "message": "Escolha", "buttonList": {"buttons": [{"id": "1", "label": "Sim"}], "image": "https://x/b.png"}}),
        ("POST", "/send-option-list", {"phone": p, "message": "Escolha", "optionList": {"title": "T", "buttonLabel": "Abrir", "options": [{"id": "a", "title": "A"}]}}),
        ("POST", "/send-reaction", {"phone": p, "messageId": "MSG1", "reaction": "👍"}),
        ("POST", "/send-text", {"phone": p, "message": "editado", "editMessageId": "OLD"}),
    ]


def test_delete_message_query(zt: ZTitus, rec: Recorder) -> None:
    rec.push(json_body={"value": True})
    assert zt.delete_message("351912345678", "ABC", True, delete_for_me=False) == {"value": True}
    r = rec.requests[0]
    assert r.method == "DELETE"
    assert r.url.path == f"{PREFIX}/messages"
    q = parse_qs(r.url.query.decode())
    assert q == {"messageId": ["ABC"], "phone": ["351912345678"], "owner": ["true"], "deleteForMe": ["false"]}


def test_phone_exists_normaliza(zt: ZTitus, rec: Recorder) -> None:
    rec.push(json_body=[{"exists": True, "phone": "351912345678", "lid": "9@lid"}])
    assert zt.phone_exists("351912345678") == {"exists": True, "phone": "351912345678", "lid": "9@lid"}
    rec.push(json_body={"exists": False})
    assert zt.phone_exists("351900000000") == {"exists": False}
    assert rec.path(0) == "/phone-exists/351912345678"


def test_paginacao(zt: ZTitus, rec: Recorder) -> None:
    zt.chats()
    zt.contacts(page=2, page_size=50)
    zt.groups(page_size=5)
    zt.queue()
    assert [rec.path(i) for i in range(4)] == [
        "/chats?page=1&pageSize=20",
        "/contacts?page=2&pageSize=50",
        "/groups?page=1&pageSize=5",
        "/queue?page=1&pageSize=20",
    ]


def test_create_group_e_set_webhooks(zt: ZTitus, rec: Recorder) -> None:
    zt.create_group("Equipa", ["351900000001", "351900000002"])
    zt.set_webhooks("https://exemplo.pt/wh", notify_sent_by_me=True)
    assert rec.body(0) == {"groupName": "Equipa", "phones": ["351900000001", "351900000002"], "autoInvite": True}
    assert rec.requests[1].method == "PUT"
    assert rec.path(1) == "/update-every-webhooks"
    assert rec.body(1) == {"value": "https://exemplo.pt/wh", "notifySentByMe": True}


def test_request_generico(zt: ZTitus, rec: Recorder) -> None:
    rec.push(json_body={"ok": 1})
    assert zt.request("POST", "/send-poll", {"phone": "1", "message": "?"}, {"x": "y z"}) == {"ok": 1}
    assert rec.requests[0].url.path == f"{PREFIX}/send-poll"
    assert parse_qs(rec.requests[0].url.query.decode()) == {"x": ["y z"]}


def test_erro_tipado(zt: ZTitus, rec: Recorder) -> None:
    rec.push(501, {"error": "Não disponível", "code": "NOT_AVAILABLE"})
    with pytest.raises(ZTitusApiError) as ei:
        zt.request("POST", "send-button-pix", {})
    e = ei.value
    assert isinstance(e, ZTitusError)
    assert (e.status, e.error, e.code) == (501, "Não disponível", "NOT_AVAILABLE")
    assert e.body == {"error": "Não disponível", "code": "NOT_AVAILABLE"}
    assert len(rec.requests) == 1


def test_401_texto_sem_repeticao(zt: ZTitus, rec: Recorder) -> None:
    rec.push(401, text="unauthorized")
    with pytest.raises(ZTitusApiError) as ei:
        zt.status()
    assert ei.value.status == 401 and ei.value.body == "unauthorized" and ei.value.error is None
    assert len(rec.requests) == 1


def test_get_repete_em_429_e_5xx(zt: ZTitus, rec: Recorder) -> None:
    waits: List[float] = []
    zt._http._sleep = waits.append
    rec.push(503, {"error": "x"})
    rec.push(429, {"error": "lento"}, headers={"Retry-After": "3"})
    rec.push(200, {"connected": True})
    assert zt.status() == {"connected": True}
    assert len(rec.requests) == 3
    assert waits[1] == 3.0  # respeita o Retry-After
    assert 0.5 <= waits[0] <= 0.5 * 1.25  # espera exponencial: base × 2^0 (+ variação)


def test_get_esgota_tentativas(zt: ZTitus, rec: Recorder) -> None:
    for _ in range(3):
        rec.push(500, {"error": "boom"})
    with pytest.raises(ZTitusApiError) as ei:
        zt.chats()
    assert ei.value.status == 500
    assert len(rec.requests) == 3


def test_post_de_envio_nunca_repete(zt: ZTitus, rec: Recorder) -> None:
    rec.push(503, {"error": "x"})
    with pytest.raises(ZTitusApiError):
        zt.send_text("1", "a")
    rec.push(429, {"error": "x"})
    with pytest.raises(ZTitusApiError):
        zt.send_text("1", "a")
    assert len(rec.requests) == 2


def test_falha_de_rede_em_post_nao_repete(rec: Recorder) -> None:
    calls = []

    def boom(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ConnectError("recusada", request=request)

    z = ZTitus("I", "T", "C", base_url="https://teste.local", transport=httpx.MockTransport(boom))
    z._http._sleep = lambda s: None
    with pytest.raises(ZTitusConnectionError):
        z.send_text("1", "a")
    assert len(calls) == 1
    with pytest.raises(ZTitusConnectionError):
        z.status()
    assert len(calls) == 1 + 3  # GET: 1 + 2 novas tentativas


def test_construtor_valida() -> None:
    with pytest.raises(ValueError):
        ZTitus("a", "", "c")
    with pytest.raises(ValueError):
        ZTitusIntegrator("")


def test_integrador(rec: Recorder) -> None:
    integ = ZTitusIntegrator("ztp_abc", base_url="https://teste.local", transport=httpx.MockTransport(rec))
    rec.push(json_body={"total": 0, "totalPage": 0, "pageSize": 10, "page": 1, "content": []})
    rec.push(json_body={"id": "NEW", "token": "NT", "due": 1})
    rec.push(200, text="")
    rec.push(json_body={"total": 1, "deleted": 1, "rejected": 0, "results": []})

    assert integ.list_instances(page_size=10, middleware="web")["total"] == 0
    assert integ.create_instance("Loja", receivedCallbackUrl="https://x/wh") == {"id": "NEW", "token": "NT", "due": 1}
    assert integ.delete_instance("NEW", "NT") is None
    integ.delete_instances([{"id": "A", "token": "B"}])

    for r in rec.requests:
        assert r.headers["Authorization"] == "Bearer ztp_abc"
        assert "Client-Token" not in r.headers
    assert rec.requests[0].url.raw_path.decode() == "/instances?page=1&pageSize=10&middleware=web"
    assert rec.requests[1].url.path == "/instances/integrator/on-demand"
    assert rec.body(1) == {"name": "Loja", "receivedCallbackUrl": "https://x/wh"}
    assert rec.requests[2].method == "DELETE"
    assert rec.requests[2].url.path == "/instances/NEW/token/NT/integrator/on-demand/delete"
    assert rec.body(3) == {"instances": [{"id": "A", "token": "B"}]}


def test_credenciais_codificadas(rec: Recorder) -> None:
    z = ZTitus("a/b", "c d", "x", base_url="https://teste.local", transport=httpx.MockTransport(rec))
    z.status()
    assert rec.requests[0].url.raw_path.decode() == "/instances/a%2Fb/token/c%20d/status"


# --------------------------------------------------------------------------- servidor local real


class _Handler(BaseHTTPRequestHandler):
    log: List[Dict[str, Any]] = []

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        _Handler.log.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "raw": raw})
        if urlsplit(self.path).path.endswith("/lento"):
            time.sleep(0.5)
        body = json.dumps({"zaapId": "Z", "messageId": "M", "id": "M"}).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    do_GET = do_POST = do_PUT = do_DELETE = _handle

    def log_message(self, *args: Any) -> None:  # silencioso
        pass


@pytest.fixture
def local_server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    _Handler.log = []
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()


def test_servidor_local_pedido_real(local_server: str) -> None:
    with ZTitus("INST123", "TOK456", "CT789", base_url=local_server) as z:
        res = z.send_text("351912345678", "Olá")
    assert res["messageId"] == "M"
    entry = _Handler.log[0]
    assert entry["method"] == "POST"
    assert entry["path"] == f"{PREFIX}/send-text"
    assert entry["headers"]["Client-Token"] == "CT789"
    assert json.loads(entry["raw"]) == {"phone": "351912345678", "message": "Olá"}


def test_servidor_local_tempo_limite(local_server: str) -> None:
    with ZTitus("INST123", "TOK456", "CT789", base_url=local_server, timeout=0.1, max_retries=0) as z:
        with pytest.raises(ZTitusTimeoutError):
            z.request("GET", "lento")
