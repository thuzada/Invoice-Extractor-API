import httpx2
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.extracao.base import PROMPT, ErroExtracao, Extracao

# Usados em ordem quando a pessoa não escolhe um modelo: (modelo, timeout em ms)
MODELOS_PADRAO = [
    ("gemini-3.5-flash-lite", 30_000),
    ("gemini-3.6-flash", 60_000),
]
TIMEOUT_MODELO_ESCOLHIDO_MS = 90_000

# Só esses justificam tentar outro modelo: lotação, falha interna ou demora
STATUS_TEMPORARIOS = {500, 502, 503, 504}


async def extrair(paginas: list[bytes], chave: str, modelo: str | None) -> Extracao:
    tentativas = [(modelo, TIMEOUT_MODELO_ESCOLHIDO_MS)] if modelo else MODELOS_PADRAO

    for nome, timeout_ms in tentativas[:-1]:
        try:
            return await _tentar(paginas, chave, nome, timeout_ms)
        except ErroExtracao as erro:
            if erro.status not in STATUS_TEMPORARIOS:
                raise

    nome, timeout_ms = tentativas[-1]
    return await _tentar(paginas, chave, nome, timeout_ms)


async def _tentar(paginas: list[bytes], chave: str, modelo: str, timeout_ms: int) -> Extracao:
    cliente = genai.Client(
        api_key=chave,
        vertexai=False,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    imagens = [types.Part.from_bytes(data=p, mime_type="image/jpeg") for p in paginas]

    try:
        resposta = await cliente.aio.models.generate_content(
            model=modelo,
            contents=imagens,
            config=types.GenerateContentConfig(
                system_instruction=PROMPT,
                response_mime_type="application/json",
            ),
        )
    except errors.APIError as erro:
        raise _traduzir(erro) from None
    except httpx2.TimeoutException:
        raise ErroExtracao(504, "O Gemini demorou demais pra responder. Tente de novo.") from None
    except httpx2.HTTPError:
        raise ErroExtracao(502, "Não foi possível conectar ao Gemini.") from None
    finally:
        await cliente.aio.aclose()

    try:
        return Extracao.model_validate_json(resposta.text or "")
    except ValidationError:
        raise ErroExtracao(502, "O Gemini respondeu fora do formato esperado. Tente de novo.") from None


def _traduzir(erro: errors.APIError) -> ErroExtracao:
    if erro.code in (401, 403) or (erro.code == 400 and "api key" in (erro.message or "").lower()):
        return ErroExtracao(401, "O Gemini recusou a chave. Confira o X-LLM-Key.")
    if erro.code == 404:
        return ErroExtracao(400, "Modelo não encontrado no Gemini. Confira o X-LLM-Model.")
    if erro.code == 429:
        return ErroExtracao(429, "Limite de uso da sua chave do Gemini atingido. Tente mais tarde.")
    if erro.code == 504:
        return ErroExtracao(504, "O Gemini demorou demais pra responder. Tente de novo.")
    return ErroExtracao(502, f"O Gemini devolveu um erro ({erro.code}). Tente de novo.")
