from dataclasses import dataclass, field
from enum import Enum

from fastapi import Header, HTTPException, Security
from fastapi.security import APIKeyHeader


class Provedor(str, Enum):
    gemini = "gemini"
    openai = "openai"
    anthropic = "anthropic"


@dataclass
class Credenciais:
    provedor: Provedor
    chave: str = field(repr=False)  # não aparece se o objeto for impresso ou logado
    modelo: str | None


# Declarar como APIKeyHeader é o que cria o botão "Authorize" no /docs
header_chave = APIKeyHeader(name="X-LLM-Key", auto_error=False)


def obter_credenciais(
    chave: str | None = Security(header_chave),
    provedor: Provedor = Header(Provedor.gemini, alias="X-LLM-Provider"),
    modelo: str | None = Header(None, alias="X-LLM-Model"),
) -> Credenciais:
    chave = (chave or "").strip()
    if not chave:
        raise HTTPException(401, "Envie a chave da sua IA no header X-LLM-Key.")

    return Credenciais(provedor=provedor, chave=chave, modelo=modelo)
