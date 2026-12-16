"""Campos fixos de cada tipo de documento."""
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from app.normalizacao import CpfCnpj, Data, Numero


class Modelo(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)


class Parte(Modelo):
    razao_social: str | None = None
    cnpj: CpfCnpj = None
    cpf: CpfCnpj = None
    inscricao_municipal: str | None = None
    endereco: str | None = None
    telefone: str | None = None
    email: str | None = None


class Servico(Modelo):
    descricao: str | None = None
    quantidade: Numero = None
    valor_unitario: Numero = None
    valor_total: Numero = None


class Valores(Modelo):
    valor_dos_servicos: Numero = None
    iss: Numero = None
    iss_aliquota: Numero = None
    valor_liquido: Numero = None


class NFSe(Modelo):
    numero: str | None = None
    data_emissao: Data = None
    data_vencimento: Data = None
    municipio: str | None = None
    prestador: Parte = Parte()
    tomador: Parte = Parte()
    servicos: list[Servico] = []
    valores: Valores = Valores()
    observacoes: str | None = None
    outros: dict[str, Any] = {}  # o que estiver na nota e não couber acima

    # A IA às vezes manda null num grupo inteiro que não achou
    @field_validator("prestador", "tomador", "valores", "outros", mode="before")
    @classmethod
    def _grupo_nulo(cls, valor):
        return {} if valor is None else valor

    @field_validator("servicos", mode="before")
    @classmethod
    def _lista_nula(cls, valor):
        return [] if valor is None else valor
