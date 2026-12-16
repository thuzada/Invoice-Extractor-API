"""Converte os valores lidos pela IA (texto, no formato BR) pra tipos de verdade.

Se um valor não puder ser convertido, vira null e entra um aviso com o original.
"""
import math
import re
from datetime import date
from typing import Annotated, Any

from pydantic import BeforeValidator, ValidationInfo


def _avisar(info: ValidationInfo, mensagem: str) -> None:
    if info.context is not None:
        info.context["avisos"].append(mensagem)


def ler_numero(valor: Any) -> float | None:
    """'R$ 1.425,00' -> 1425.0 | '5%' -> 5.0 | '1425.00' -> 1425.0"""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor) if math.isfinite(valor) else None

    texto = re.sub(r"R\$|%|\s", "", str(valor))
    if re.fullmatch(r"-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?", texto):  # 1.425,00  1.200  10,5  300
        return float(texto.replace(".", "").replace(",", "."))
    if re.fullmatch(r"-?\d+\.\d+", texto):  # 1425.00
        return float(texto)
    return None


def ler_data(valor: Any) -> str | None:
    """'10/12/2026' -> '2026-12-10'"""
    texto = str(valor).strip()
    br = re.match(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?!\d)", texto)
    iso = re.match(r"(\d{4})-(\d{2})-(\d{2})(?!\d)", texto)
    if br:
        dia, mes, ano = map(int, br.groups())
    elif iso:
        ano, mes, dia = map(int, iso.groups())
    else:
        return None
    try:
        return date(ano, mes, dia).isoformat()
    except ValueError:  # 31/02, por exemplo
        return None


def _conversor(funcao):
    def converter(valor: Any, info: ValidationInfo):
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            return None
        resultado = funcao(valor)
        if resultado is None:
            _avisar(info, f"Não foi possível interpretar {info.field_name}: {valor}")
        return resultado

    return BeforeValidator(converter)


def _limpar_documento(valor: Any) -> str | None:
    if valor is None:
        return None
    return re.sub(r"[^0-9A-Za-z]", "", str(valor)).upper() or None


Numero = Annotated[float | None, _conversor(ler_numero)]
Data = Annotated[str | None, _conversor(ler_data)]
CpfCnpj = Annotated[str | None, BeforeValidator(_limpar_documento)]
