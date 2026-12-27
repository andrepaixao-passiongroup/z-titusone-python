# ztitusone — SDK oficial do Z·TitusOne para Python

Cliente da **API de WhatsApp do Z·TitusOne** (<https://z.titusone.pt>), compatível com a Z-API.
Tipado, para Python 3.9 ou superior, com [httpx](https://www.python-httpx.org/).

- Métodos prontos para o essencial (texto, imagem, documento, áudio, vídeo, localização, link, botões, listas, reações, grupos, webhooks, fila).
- `request()` para **todas** as outras rotas da referência (216 operações).
- Verificação dos webhooks assinados, com comparação em tempo constante e janela de 5 minutos.
- Erros tipados, tempo limite configurável e novas tentativas automáticas em 429/5xx (nunca num envio).

Documentação completa da API: <https://z.titusone.pt/docs>

## Instalação

```bash
pip install ztitusone
```

> O pacote ainda não está publicado no PyPI. Até lá, instale a partir do ficheiro ou do repositório:
>
> ```bash
> # a partir do ficheiro
> pip install ztitusone-0.1.0-py3-none-any.whl
>
> # a partir da pasta ou do git
> pip install ./python
> pip install "git+https://github.com/andrepaixao-passiongroup/z-titusone-python.git"
> ```

## Em 5 linhas

```python
from ztitusone import ZTitus

zt = ZTitus(instance_id="SEU_ID", token="SEU_TOKEN", client_token="SEU_CLIENT_TOKEN")
res = zt.send_text("351912345678", "Olá! Isto foi enviado pelo Z·TitusOne.")
print("Na fila:", res["messageId"])
```

> Guarde o `token` e o `client_token` só no servidor (variáveis de ambiente). Quem os tiver controla o número.

## Configuração

```python
import os
from ztitusone import ZTitus

with ZTitus(
    os.environ["ZT_ID"],
    os.environ["ZT_TOKEN"],
    os.environ["ZT_CLIENT_TOKEN"],
    timeout=15.0,          # segundos, por tentativa (por omissão 30)
    max_retries=2,         # novas tentativas em 429/5xx/falha de rede, só em GET/PUT/DELETE
    retry_base_delay=0.5,  # espera base, duplica a cada tentativa (respeita o Retry-After)
    # base_url="https://z.titusone.pt", headers={...}, http_client=httpx.Client(...)
) as zt:
    print(zt.status())
```

Os **envios (POST) nunca se repetem automaticamente**, para não haver mensagens em duplicado.

## Métodos

| Método | Rota |
|---|---|
| `status()` | `GET /status` |
| `send_text(phone, message, delay_message=, delay_typing=, edit_message_id=)` | `POST /send-text` |
| `send_image(phone, image, caption=, view_once=, message_id=)` | `POST /send-image` |
| `send_document(phone, document, "pdf", file_name=, caption=)` | `POST /send-document/{extension}` |
| `send_audio(phone, audio, waveform=, view_once=)` | `POST /send-audio` |
| `send_video(phone, video, caption=, view_once=)` | `POST /send-video` |
| `send_location(phone, title=, address=, latitude=, longitude=)` | `POST /send-location` |
| `send_link(phone, message=, image=, link_url=, title=, link_description=, link_type=)` | `POST /send-link` |
| `send_button_list(phone, message, [{"id": "1", "label": "Sim"}], image=)` | `POST /send-button-list` |
| `send_option_list(phone, message, title=, button_label=, options=[...])` | `POST /send-option-list` |
| `send_reaction(phone, message_id, "👍")` | `POST /send-reaction` |
| `delete_message(phone, message_id, owner, delete_for_me=)` | `DELETE /messages` |
| `phone_exists(phone)` → `{"exists": …, "phone": …, "lid": …}` | `GET /phone-exists/{phone}` |
| `chats(page=, page_size=)`, `contacts(...)`, `groups(...)` | `GET /chats`, `/contacts`, `/groups` |
| `create_group(group_name, phones, auto_invite=True)` | `POST /create-group` |
| `set_webhooks(url, notify_sent_by_me=)` | `PUT /update-every-webhooks` |
| `queue(page=, page_size=)` | `GET /queue` |

Opções da API sem argumento próprio passam-se com o nome original: `zt.send_text(phone, "…", editMessageId="…")`.
`image`, `document`, `audio` e `video` aceitam um URL ou Base64. Os números escrevem-se só com dígitos e o indicativo (`351912345678`); os grupos terminam em `-group`.

### Qualquer outra rota

```python
zt.request("POST", "send-poll", {"phone": "351912345678", "message": "Almoço?", "poll": [{"name": "Sim"}, {"name": "Não"}]})
chat = zt.request("GET", "chats/351912345678")
```

## Erros

```python
from ztitusone import ZTitusApiError, ZTitusTimeoutError, ZTitusConnectionError

try:
    zt.send_text("351912345678", "Olá")
except ZTitusApiError as e:
    print(e.status, e.error, e.code)   # ex.: 401 "…" None · 501 "…" "NOT_AVAILABLE"
except ZTitusTimeoutError:
    ...                                # sem resposta dentro do tempo limite
except ZTitusConnectionError:
    ...                                # falha de rede
```

Todos herdam de `ZTitusError`. `e.body` traz o corpo completo da resposta.

## Webhooks

```python
zt.set_webhooks("https://o-seu-sistema.pt/webhooks/whatsapp")
```

Se definir um **segredo** no painel › Webhooks, cada entrega leva `X-ZTitus-Timestamp` e `X-ZTitus-Signature`. Confirme-a com o corpo **cru**:

```python
import os
from flask import Flask, request, abort
from ztitusone import parse_webhook, WebhookVerificationError

app = Flask(__name__)

@app.post("/webhooks/whatsapp")
def whatsapp():
    try:
        ev = parse_webhook(request.get_data(), request.headers, os.environ["ZT_WEBHOOK_SECRET"])
    except WebhookVerificationError:
        abort(401)
    if ev.get("type") == "ReceivedCallback" and not ev.get("fromMe") and "text" in ev:
        print(ev.get("senderName"), ev["text"]["message"])
    return "", 200   # responda depressa (menos de 10 s)
```

- `verify_webhook(raw_body, headers, secret)` devolve `True`/`False`.
- `parse_webhook(...)` verifica e devolve o evento (dict, tipado como `ReceivedCallback`, `DeliveryCallback`, `MessageStatusCallback`, `ConnectedCallback` ou `DisconnectedCallback`), ou lança `WebhookVerificationError`.
- Aceita os cabeçalhos do Flask, FastAPI/Starlette, Django (`request.headers` ou `request.META`) ou um `dict`. Janela de 5 minutos (`tolerance=300`).

## Integradores (criar instâncias por API)

```python
from ztitusone import ZTitusIntegrator

integ = ZTitusIntegrator(os.environ["ZT_INTEGRATOR_TOKEN"])  # ztp_…
nova = integ.create_instance("Loja do Porto", receivedCallbackUrl="https://…/wh")
lista = integ.list_instances(page=1, page_size=20)
integ.delete_instance(nova["id"], nova["token"])
```

## Vem da Z-API?

O Z·TitusOne usa os mesmos caminhos, corpos, respostas e webhooks. Troque as credenciais e o endereço base; o resto continua igual. Guia na documentação, secção «Migrar da Z-API»: <https://z.titusone.pt/docs>.

## Desenvolvimento

```bash
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest          # testes com transporte falso e servidor local (nunca a API real)
```

## Licença

MIT © TitusOne
