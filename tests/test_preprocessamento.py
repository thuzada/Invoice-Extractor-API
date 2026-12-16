import io
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from PIL import Image
from pypdf import PdfWriter

from app.preprocessamento import DocumentoInvalido, preparar


def pdf(paginas, senha=None):
    escritor = PdfWriter()
    for _ in range(paginas):
        escritor.add_blank_page(width=595, height=842)
    if senha:
        escritor.encrypt(senha)
    saida = io.BytesIO()
    escritor.write(saida)
    return saida.getvalue()


def imagem(formato, tamanho=(800, 400), modo="RGB", **opcoes):
    saida = io.BytesIO()
    Image.new(modo, tamanho).save(saida, formato, **opcoes)
    return saida.getvalue()


@pytest.mark.parametrize("paginas", [1, 3, 10])
def test_uma_imagem_por_pagina(paginas):
    assert len(preparar(pdf(paginas), "application/pdf")) == paginas


@pytest.mark.parametrize(
    "conteudo,mensagem",
    [(pdf(11), "limite é 10"), (pdf(1, senha="123"), "senha"), (b"%PDF-1.7 lixo", "corrompido")],
)
def test_pdf_invalido(conteudo, mensagem):
    with pytest.raises(DocumentoInvalido, match=mensagem):
        preparar(conteudo, "application/pdf")


def test_imagem_corrompida():
    with pytest.raises(DocumentoInvalido, match="corrompida"):
        preparar(b"\xff\xd8\xff lixo", "image/jpeg")


def test_imagem_bomba():
    with pytest.raises(DocumentoInvalido, match="resolução"):
        preparar(imagem("PNG", (8000, 6000), "1"), "image/png")


def test_foto_deitada_sai_em_pe():
    exif = Image.Exif()
    exif[0x0112] = 6
    [saida] = preparar(imagem("JPEG", exif=exif), "image/jpeg")
    assert Image.open(io.BytesIO(saida)).size == (400, 800)


def test_reduz_foto_grande():
    [saida] = preparar(imagem("JPEG", (6000, 3000)), "image/jpeg")
    assert Image.open(io.BytesIO(saida)).size == (2000, 1000)


def test_transparencia_vira_branco():
    [saida] = preparar(imagem("PNG", (50, 50), "RGBA"), "image/png")
    assert Image.open(io.BytesIO(saida)).getpixel((25, 25)) == (255, 255, 255)


@pytest.mark.parametrize("arquivo", sorted(Path("exemplos").glob("*.pdf")), ids=lambda p: p.name)
def test_exemplos_renderizam_com_conteudo(arquivo):
    [saida] = preparar(arquivo.read_bytes(), "application/pdf")
    minimo, maximo = Image.open(io.BytesIO(saida)).convert("L").getextrema()
    assert minimo < 100 and maximo > 240  # tem texto escuro em fundo claro
