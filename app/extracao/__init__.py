from app.credenciais import Credenciais, Provedor
from app.extracao import gemini
from app.extracao.base import ErroExtracao, Extracao

# Pra adicionar um provedor: criar o arquivo dele e registrar aqui
PROVEDORES = {
    Provedor.gemini: gemini.extrair,
}


async def extrair_dados(paginas: list[bytes], credenciais: Credenciais) -> Extracao:
    funcao = PROVEDORES.get(credenciais.provedor)
    if funcao is None:
        raise ErroExtracao(501, f"O provedor {credenciais.provedor.value} ainda não está disponível.")
    return await funcao(paginas, credenciais.chave, credenciais.modelo)
