import io
import threading

import pypdfium2 as pdfium
from PIL import Image, ImageOps

MAXIMO_PAGINAS = 10
LADO_MAXIMO = 2000  # pixels: dá pra ler letra pequena sem mandar uma imagem gigante
MAXIMO_PIXELS = 40_000_000  # acima disso, abrir a imagem consumiria memória demais

# O PDFium não é thread-safe, e a API processa requisições em threads diferentes
_trava_pdfium = threading.Lock()


class DocumentoInvalido(Exception):
    """O arquivo tem o formato certo, mas não dá pra processar."""


def preparar(conteudo: bytes, formato: str) -> list[bytes]:
    """Recebe um PDF, JPG ou PNG e devolve uma lista de JPEGs, um por página."""
    if formato == "application/pdf":
        with _trava_pdfium:
            return _preparar_pdf(conteudo)
    return [_preparar_imagem(conteudo)]


def _para_jpeg(imagem: Image.Image) -> bytes:
    # JPEG não tem transparência: põe fundo branco, senão vira preto
    imagem = imagem.convert("RGBA")
    fundo = Image.new("RGB", imagem.size, "white")
    fundo.paste(imagem, mask=imagem.getchannel("A"))

    saida = io.BytesIO()
    fundo.save(saida, format="JPEG", quality=85)
    return saida.getvalue()


def _preparar_pdf(conteudo: bytes) -> list[bytes]:
    try:
        pdf = pdfium.PdfDocument(conteudo)
    except pdfium.PdfiumError as erro:
        if getattr(erro, "err_code", None) == pdfium.raw.FPDF_ERR_PASSWORD:
            raise DocumentoInvalido("O PDF está protegido por senha.") from None
        raise DocumentoInvalido("Não foi possível ler o PDF. Ele pode estar corrompido.") from None

    try:
        total = len(pdf)
        if total == 0:
            raise DocumentoInvalido("O PDF não tem páginas.")
        if total > MAXIMO_PAGINAS:
            raise DocumentoInvalido(f"O PDF tem {total} páginas. O limite é {MAXIMO_PAGINAS}.")

        pdf.init_forms()  # pra campos de formulário preenchidos aparecerem na imagem
        paginas = []
        for pagina in pdf:
            # 200 DPI (o PDF mede em 72 por polegada), sem passar do lado máximo
            escala = min(200 / 72, LADO_MAXIMO / max(pagina.get_size()))
            paginas.append(_para_jpeg(pagina.render(scale=escala).to_pil()))
            pagina.close()
        return paginas
    except DocumentoInvalido:
        raise
    except Exception as erro:
        raise DocumentoInvalido("Não foi possível ler o PDF. Ele pode estar corrompido.") from erro
    finally:
        pdf.close()


def _preparar_imagem(conteudo: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(conteudo)) as original:
            # O open só lê o cabeçalho: dá pra recusar antes de carregar os pixels
            if original.width * original.height > MAXIMO_PIXELS:
                raise DocumentoInvalido("A imagem tem resolução alta demais. O limite é 40 megapixels.")

            # Foto de celular guarda a rotação nos metadados (EXIF): aplica nos pixels
            imagem = ImageOps.exif_transpose(original)
            imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
            return _para_jpeg(imagem)
    except DocumentoInvalido:
        raise
    except Image.DecompressionBombError:
        raise DocumentoInvalido("A imagem tem resolução alta demais. O limite é 40 megapixels.") from None
    except Exception as erro:
        raise DocumentoInvalido("Não foi possível ler a imagem. Ela pode estar corrompida.") from erro
