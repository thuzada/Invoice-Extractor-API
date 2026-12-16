import io
import json
import os
from types import SimpleNamespace

import pytest

os.environ["LIMITE_POR_MINUTO"] = "0"  # o limite por IP tem teste próprio

from fastapi.testclient import TestClient  # noqa: E402
from google.genai import models  # noqa: E402
from PIL import Image  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def cliente():
    return TestClient(app)


@pytest.fixture
def png():
    saida = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(saida, "PNG")
    return saida.getvalue()


@pytest.fixture
def gemini(monkeypatch):
    """Substitui o Gemini. Cada item da lista é uma resposta (dict ou str) ou uma exceção."""
    falso = SimpleNamespace(respostas=[], modelos=[])

    async def generate_content(self, *, model, **kwargs):
        falso.modelos.append(model)
        resposta = falso.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        if isinstance(resposta, dict):
            resposta = json.dumps(resposta)
        return SimpleNamespace(text=resposta)

    monkeypatch.setattr(models.AsyncModels, "generate_content", generate_content)
    return falso


@pytest.fixture
def enviar(cliente, png):
    def _enviar(conteudo=None, headers=None):
        return cliente.post(
            "/extrair",
            headers={"X-LLM-Key": "chave-de-teste"} if headers is None else headers,
            files={"arquivo": ("nota", png if conteudo is None else conteudo)},
        )

    return _enviar
