import httpx2
import pytest
from google.genai import errors
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.protecoes import LimitePorIP

OK = {"tipo": "recibo", "dados": {"valor": "R$ 50,00"}}


def erro_api(codigo, mensagem="erro"):
    return errors.APIError(codigo, {"error": {"code": codigo, "message": mensagem}})


def test_health(cliente):
    assert cliente.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, {"X-LLM-Key": "   "}])
def test_sem_chave(enviar, headers):
    assert enviar(headers=headers).status_code == 401


def test_provedor_invalido(enviar):
    assert enviar(headers={"X-LLM-Key": "x", "X-LLM-Provider": "banana"}).status_code == 422


@pytest.mark.parametrize("provedor", ["openai", "anthropic"])
def test_provedor_ainda_indisponivel(enviar, provedor):
    assert enviar(headers={"X-LLM-Key": "x", "X-LLM-Provider": provedor}).status_code == 501


@pytest.mark.parametrize("conteudo,status", [(b"", 400), (b"texto", 415), (b"MZ exe", 415)])
def test_arquivo_recusado(enviar, conteudo, status):
    assert enviar(conteudo).status_code == status


def test_arquivo_grande(enviar):
    assert enviar(b"%PDF-" + b"0" * (11 * 1024 * 1024)).status_code == 413


def test_upload_grande_sem_content_length(cliente):
    def pedacos():
        yield b'--x\r\nContent-Disposition: form-data; name="arquivo"; filename="a.pdf"\r\n\r\n'
        for _ in range(12):
            yield b"0" * (1024 * 1024)
        yield b"\r\n--x--\r\n"

    resposta = cliente.post(
        "/extrair",
        headers={"X-LLM-Key": "x", "Content-Type": "multipart/form-data; boundary=x"},
        content=pedacos(),
    )
    assert resposta.status_code == 413


def test_sucesso(enviar, gemini):
    gemini.respostas = [OK]
    resposta = enviar()
    assert resposta.status_code == 200
    assert resposta.json() == {"arquivo": "nota", "avisos": [], **OK}


def test_nao_e_documento(enviar, gemini):
    gemini.respostas = [{"tipo": "desconhecido", "dados": {}}]
    assert enviar().status_code == 422


@pytest.mark.parametrize(
    "falha,status",
    [
        (erro_api(400, "API key not valid."), 401),
        (erro_api(429), 429),
    ],
)
def test_erros_que_nao_tentam_outro_modelo(enviar, gemini, falha, status):
    gemini.respostas = [falha]
    assert enviar().status_code == status
    assert len(gemini.modelos) == 1


@pytest.mark.parametrize(
    "falha", [erro_api(503), erro_api(504), httpx2.ReadTimeout("x"), httpx2.ConnectError("x"), "nao e json"]
)
def test_fallback_de_modelo(enviar, gemini, falha):
    gemini.respostas = [falha, OK]
    assert enviar().status_code == 200
    assert gemini.modelos == ["gemini-3.5-flash-lite", "gemini-3.6-flash"]


@pytest.mark.parametrize(
    "falha,status", [(erro_api(503), 502), (httpx2.ReadTimeout("x"), 504), (httpx2.ConnectError("x"), 502)]
)
def test_todos_os_modelos_falham(enviar, gemini, falha, status):
    gemini.respostas = [falha, falha]
    assert enviar().status_code == status


def test_modelo_escolhido_nao_troca(enviar, gemini):
    gemini.respostas = [erro_api(503)]
    assert enviar(headers={"X-LLM-Key": "x", "X-LLM-Model": "meu-modelo"}).status_code == 502
    assert gemini.modelos == ["meu-modelo"]


def test_limite_por_ip(monkeypatch):
    monkeypatch.setenv("LIMITE_POR_MINUTO", "3")
    app = Starlette(routes=[Route("/extrair", lambda r: PlainTextResponse("ok"))])
    cliente = TestClient(LimitePorIP(app))
    assert [cliente.get("/extrair").status_code for _ in range(5)] == [200, 200, 200, 429, 429]
