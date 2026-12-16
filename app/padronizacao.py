"""Etapa entre a IA e a resposta: aplica o schema do tipo, normaliza e valida."""
from pydantic import ValidationError

from app.extracao import ErroExtracao, Extracao
from app.schemas import NFSe
from app.validacao import conferir_nfse


def padronizar(extracao: Extracao) -> Extracao:
    # Por enquanto só a NFS-e tem campos fixos. Os outros tipos passam como vieram.
    if extracao.tipo != "nfse":
        return extracao

    contexto = {"avisos": []}
    try:
        nota = NFSe.model_validate(extracao.dados, context=contexto)
    except ValidationError:
        raise ErroExtracao(502, "A IA respondeu fora do formato esperado. Tente de novo.") from None

    return Extracao(
        tipo="nfse",
        dados=nota.model_dump(),
        avisos=extracao.avisos + contexto["avisos"] + conferir_nfse(nota),
    )
