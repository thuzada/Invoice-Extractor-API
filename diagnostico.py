"""Testa o Gemini por partes, pra descobrir onde a extração trava."""
import getpass
import os
import time
from pathlib import Path

from google import genai
from google.genai import errors, types

from app.preprocessamento import preparar

NOTA = Path(__file__).parent / "exemplos" / "nfse_simples.pdf"
MODELOS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]

chave = os.environ.get("CHAVE_TESTE") or getpass.getpass("Cole a chave do Gemini (não aparece na tela) e dê Enter: ").strip()
cliente = genai.Client(api_key=chave, vertexai=False, http_options=types.HttpOptions(timeout=60_000))
paginas = preparar(NOTA.read_bytes(), "application/pdf")
imagem = types.Part.from_bytes(data=paginas[0], mime_type="image/jpeg")


def testar(nome, funcao):
    print(f"{nome:<38}", end="", flush=True)
    inicio = time.time()
    try:
        funcao()
        resultado = "ok"
    except errors.APIError as e:
        resultado = f"erro {e.code}: {(e.message or '')[:160]}"
    except Exception as e:
        resultado = f"{type(e).__name__}: {str(e)[:160]}"
    print(f"{time.time() - inicio:6.1f}s  {resultado.replace(chave, '***')}")


testar("conexão (listar modelos)", lambda: next(iter(cliente.models.list())))
for m in MODELOS:
    testar(f"{m} | só texto", lambda m=m: cliente.models.generate_content(model=m, contents="Responda só: ok"))
    testar(f"{m} | com a nota", lambda m=m: cliente.models.generate_content(model=m, contents=[imagem, "Qual o valor líquido?"]))
