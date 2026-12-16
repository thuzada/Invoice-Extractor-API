import base64

import openai

from app.extracao.base import PROMPT, ErroExtracao, Extracao, interpretar

MODELO_PADRAO = "gpt-6.1-terra"
TIMEOUT_S = 120


async def extrair(paginas: list[bytes], chave: str, modelo: str | None) -> Extracao:
    conteudo = [
        {"type": "input_image", "image_url": "data:image/jpeg;base64," + base64.b64encode(p).decode()}
        for p in paginas
    ]
    conteudo.append({"type": "input_text", "text": "Extraia os dados deste documento em JSON."})

    try:
        # base_url fixo: a chave da pessoa só pode ir pra OpenAI
        async with openai.AsyncOpenAI(
            api_key=chave, base_url="https://api.openai.com/v1", timeout=TIMEOUT_S, max_retries=0
        ) as cliente:
            resposta = await cliente.responses.create(
                model=modelo or MODELO_PADRAO,
                instructions=PROMPT,
                input=[{"role": "user", "content": conteudo}],
                text={"format": {"type": "json_object"}},
                store=False,  # pede pra OpenAI não guardar o documento na conta
            )
    except openai.APITimeoutError:
        raise ErroExtracao(504, "A OpenAI demorou demais pra responder. Tente de novo.") from None
    except openai.APIConnectionError:
        raise ErroExtracao(502, "Não foi possível conectar à OpenAI.") from None
    except (openai.AuthenticationError, openai.PermissionDeniedError):
        raise ErroExtracao(401, "A OpenAI recusou a chave. Confira o X-LLM-Key.") from None
    except openai.NotFoundError:
        raise ErroExtracao(400, "Modelo não encontrado na OpenAI. Confira o X-LLM-Model.") from None
    except openai.RateLimitError:
        raise ErroExtracao(429, "Limite de uso atingido ou conta da OpenAI sem créditos de API.") from None
    except openai.APIStatusError as erro:
        raise ErroExtracao(502, f"A OpenAI devolveu um erro ({erro.status_code}). Tente de novo.") from None

    return interpretar(resposta.output_text, "A OpenAI")
