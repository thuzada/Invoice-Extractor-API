import base64

import anthropic

from app.extracao.base import PROMPT, ErroExtracao, Extracao, interpretar

MODELO_PADRAO = "claude-opus-5-5"
TIMEOUT_S = 120


async def extrair(paginas: list[bytes], chave: str, modelo: str | None) -> Extracao:
    conteudo = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": base64.standard_b64encode(p).decode(),
            },
        }
        for p in paginas
    ]
    conteudo.append({"type": "text", "text": "Extraia os dados deste documento em JSON."})
    pedido = {
        "max_tokens": 16000,
        "system": PROMPT,
        "messages": [{"role": "user", "content": conteudo}],
    }

    try:
        # base_url fixo: a chave da pessoa só pode ir pra Anthropic
        async with anthropic.AsyncAnthropic(
            api_key=chave, base_url="https://api.anthropic.com", timeout=TIMEOUT_S, max_retries=0
        ) as cliente:
            if modelo:
                resposta = await cliente.messages.create(model=modelo, **pedido)
            else:
                # Se o modelo padrão recusar o pedido, a própria API tenta em outro
                resposta = await cliente.beta.messages.create(
                    model=MODELO_PADRAO,
                    betas=["server-side-fallback-2026-07-01"],
                    fallbacks="default",
                    **pedido,
                )
    except anthropic.APITimeoutError:
        raise ErroExtracao(504, "A Anthropic demorou demais pra responder. Tente de novo.") from None
    except anthropic.APIConnectionError:
        raise ErroExtracao(502, "Não foi possível conectar à Anthropic.") from None
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
        raise ErroExtracao(401, "A Anthropic recusou a chave. Confira o X-LLM-Key.") from None
    except anthropic.NotFoundError:
        raise ErroExtracao(400, "Modelo não encontrado na Anthropic. Confira o X-LLM-Model.") from None
    except anthropic.RateLimitError:
        raise ErroExtracao(429, "Limite de uso da sua chave da Anthropic atingido. Tente mais tarde.") from None
    except anthropic.APIStatusError as erro:
        if "credit balance" in str(erro.message).lower():
            raise ErroExtracao(429, "A sua conta da Anthropic está sem créditos de API.") from None
        raise ErroExtracao(502, f"A Anthropic devolveu um erro ({erro.status_code}). Tente de novo.") from None

    if resposta.stop_reason == "refusal":
        raise ErroExtracao(422, "A Anthropic se recusou a processar esse documento.")
    if resposta.stop_reason == "max_tokens":
        raise ErroExtracao(502, "O documento é grande demais pra uma resposta só. Envie menos páginas.")

    return interpretar("".join(b.text for b in resposta.content if b.type == "text"), "A Anthropic")
