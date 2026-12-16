import pytest

from app.extracao import Extracao
from app.normalizacao import ler_data, ler_numero
from app.padronizacao import padronizar
from app.validacao import cnpj_valido, cpf_valido


@pytest.mark.parametrize(
    "entrada,esperado",
    [("R$ 1.425,00", 1425.0), ("5%", 5.0), ("1425.00", 1425.0), ("1.200", 1200.0), ("3,10", 3.1), (75, 75.0), ("1.4??,00", None)],
)
def test_ler_numero(entrada, esperado):
    assert ler_numero(entrada) == esperado


@pytest.mark.parametrize(
    "entrada,esperado",
    [("10/12/2026", "2026-12-10"), ("03.12.2026", "2026-12-03"), ("2026-12-10", "2026-12-10"), ("31/02/2026", None), ("ontem", None)],
)
def test_ler_data(entrada, esperado):
    assert ler_data(entrada) == esperado


@pytest.mark.parametrize(
    "cnpj,valido",
    [("11222333000181", True), ("11222333000182", False), ("12ABC34501DE35", True), ("00000000000000", False), ("123", False)],
)
def test_cnpj(cnpj, valido):
    assert cnpj_valido(cnpj) is valido


@pytest.mark.parametrize("cpf,valido", [("12345678909", True), ("12345678908", False), ("11111111111", False)])
def test_cpf(cpf, valido):
    assert cpf_valido(cpf) is valido


def avisos(**dados):
    return padronizar(Extracao(tipo="nfse", dados=dados)).avisos


def test_nota_correta():
    assert avisos(
        servicos=[{"quantidade": 10, "valor_unitario": "120,00", "valor_total": "1.200,00"}],
        valores={"valor_dos_servicos": "1.200,00", "iss": "60,00", "iss_aliquota": "5%"},
    ) == []


def test_soma_dos_servicos():
    [aviso] = avisos(servicos=[{"valor_total": "900,00"}, {"valor_total": "350,00"}], valores={"valor_dos_servicos": "1.350,00"})
    assert "somam 1250.00" in aviso


def test_conta_do_item():
    [aviso] = avisos(servicos=[{"quantidade": 10, "valor_unitario": "120,00", "valor_total": "1.300,00"}])
    assert "Serviço 1" in aviso


def test_conta_do_iss():
    [aviso] = avisos(valores={"valor_dos_servicos": "1.500,00", "iss": "90,00", "iss_aliquota": "5%"})
    assert "ISS" in aviso


def test_cnpj_invalido_gera_aviso():
    assert avisos(prestador={"cnpj": "00.000.000/0000-00"}) == ["CNPJ do prestador é inválido: 00000000000000"]


def test_valor_ilegivel_vira_null_com_aviso():
    resultado = padronizar(Extracao(tipo="nfse", dados={"valores": {"valor_liquido": "1.4??,00"}}))
    assert resultado.dados["valores"]["valor_liquido"] is None
    assert "valor_liquido" in resultado.avisos[0]


def test_grupos_nulos():
    assert avisos(prestador=None, tomador=None, servicos=None, valores=None, outros=None) == []


def test_outros_tipos_passam_como_vieram():
    extracao = Extracao(tipo="recibo", dados={"valor": "R$ 50,00"})
    assert padronizar(extracao) == extracao
