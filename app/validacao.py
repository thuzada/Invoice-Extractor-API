"""Confere o que dá pra conferir por cálculo: dígitos de CPF/CNPJ e as contas da nota."""
import re

from app.schemas import NFSe

TOLERANCIA = 0.05  # diferenças de arredondamento


def _digito(base: str, pesos: list[int]) -> str:
    # ord - 48 dá o próprio valor pros números e também vale pro CNPJ alfanumérico
    resto = sum((ord(c) - 48) * p for c, p in zip(base, pesos)) % 11
    return "0" if resto < 2 else str(11 - resto)


def cnpj_valido(cnpj: str) -> bool:
    if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", cnpj) or len(set(cnpj)) == 1:
        return False
    pesos = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return cnpj[12] == _digito(cnpj[:12], pesos[1:]) and cnpj[13] == _digito(cnpj[:13], pesos)


def cpf_valido(cpf: str) -> bool:
    if not re.fullmatch(r"\d{11}", cpf) or len(set(cpf)) == 1:
        return False
    return cpf[9] == _digito(cpf[:9], list(range(10, 1, -1))) and cpf[10] == _digito(
        cpf[:10], list(range(11, 1, -1))
    )


def _difere(a: float, b: float) -> bool:
    return abs(a - b) > TOLERANCIA


def conferir_nfse(nota: NFSe) -> list[str]:
    avisos = []

    for papel, parte in (("prestador", nota.prestador), ("tomador", nota.tomador)):
        if parte.cnpj and not cnpj_valido(parte.cnpj):
            avisos.append(f"CNPJ do {papel} é inválido: {parte.cnpj}")
        if parte.cpf and not cpf_valido(parte.cpf):
            avisos.append(f"CPF do {papel} é inválido: {parte.cpf}")

    for i, s in enumerate(nota.servicos, 1):
        if None not in (s.quantidade, s.valor_unitario, s.valor_total):
            esperado = s.quantidade * s.valor_unitario
            if _difere(esperado, s.valor_total):
                avisos.append(
                    f"Serviço {i}: {s.quantidade:g} x {s.valor_unitario:.2f} dá {esperado:.2f}, "
                    f"mas o total na nota é {s.valor_total:.2f}"
                )

    v = nota.valores
    totais = [s.valor_total for s in nota.servicos]
    if totais and None not in totais and v.valor_dos_servicos is not None:
        if _difere(sum(totais), v.valor_dos_servicos):
            avisos.append(
                f"Os serviços somam {sum(totais):.2f}, mas o valor dos serviços "
                f"na nota é {v.valor_dos_servicos:.2f}"
            )

    if None not in (v.valor_dos_servicos, v.iss, v.iss_aliquota):
        esperado = v.valor_dos_servicos * v.iss_aliquota / 100
        if _difere(esperado, v.iss):
            avisos.append(
                f"{v.iss_aliquota:g}% de {v.valor_dos_servicos:.2f} dá {esperado:.2f}, mas o ISS "
                f"na nota é {v.iss:.2f} (confira se há deduções na base de cálculo)"
            )

    return avisos
