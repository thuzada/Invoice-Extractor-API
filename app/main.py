from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.credenciais import Credenciais, obter_credenciais
from app.extracao import ErroExtracao, extrair_dados
from app.padronizacao import padronizar
from app.preprocessamento import DocumentoInvalido, preparar
from app.protecoes import LimiteDeCorpo, LimitePorIP

app = FastAPI(
    title="Extrator de Notas",
    description="Extrai dados de documentos e devolve em JSON.",
    version="0.1.0",
)

TAMANHO_MAXIMO = 10 * 1024 * 1024  # 10 MB

# A folga de 64 KB é pro que o multipart acrescenta em volta do arquivo
app.add_middleware(LimiteDeCorpo, maximo=TAMANHO_MAXIMO + 64 * 1024)
app.add_middleware(LimitePorIP)

# Todo arquivo desses formatos começa com uma sequência fixa de bytes
ASSINATURAS = {
    b"%PDF-": "application/pdf",
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


def detectar_formato(conteudo: bytes) -> str | None:
    for assinatura, formato in ASSINATURAS.items():
        if conteudo.startswith(assinatura):
            return formato
    return None


@app.get("/", include_in_schema=False)
def pagina():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/extrair")
async def extrair(
    arquivo: UploadFile,
    credenciais: Credenciais = Depends(obter_credenciais),
):
    # Lê no máximo 1 byte além do limite: o bastante pra saber se passou
    conteudo = await arquivo.read(TAMANHO_MAXIMO + 1)

    if not conteudo:
        raise HTTPException(400, "O arquivo está vazio.")

    if len(conteudo) > TAMANHO_MAXIMO:
        raise HTTPException(413, "O arquivo passa do limite de 10 MB.")

    formato = detectar_formato(conteudo)
    if formato is None:
        raise HTTPException(415, "Formato não suportado. Envie PDF, JPG ou PNG.")

    # É trabalho pesado de CPU: roda em outra thread pra não travar a API
    try:
        paginas = await run_in_threadpool(preparar, conteudo, formato)
    except DocumentoInvalido as erro:
        raise HTTPException(422, str(erro))

    try:
        resultado = padronizar(await extrair_dados(paginas, credenciais))
    except ErroExtracao as erro:
        raise HTTPException(erro.status, erro.mensagem)

    if resultado.tipo == "desconhecido":
        raise HTTPException(422, "O arquivo não parece ser um documento reconhecível.")

    return {"arquivo": arquivo.filename, **resultado.model_dump()}
