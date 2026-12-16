"""Proteções pra quando a API está exposta na internet: tamanho do corpo e limite por IP."""
import os
import time
from collections import defaultdict, deque

from starlette.responses import JSONResponse


class _CorpoGrandeDemais(Exception):
    pass


class LimiteDeCorpo:
    """Corta o upload enquanto ele chega, sem esperar o arquivo inteiro."""

    def __init__(self, app, maximo: int):
        self.app = app
        self.maximo = maximo

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        recusa = JSONResponse({"detail": "O arquivo passa do limite de 10 MB."}, 413)
        declarado = dict(scope["headers"]).get(b"content-length", b"")
        if declarado.isdigit() and int(declarado) > self.maximo:
            return await recusa(scope, receive, send)

        recebido = 0
        estourou = False
        iniciou = False

        async def receber():
            nonlocal recebido, estourou
            mensagem = await receive()
            if mensagem["type"] == "http.request":
                recebido += len(mensagem.get("body", b""))
                if recebido > self.maximo:
                    estourou = True
                    raise _CorpoGrandeDemais
            return mensagem

        async def enviar(mensagem):
            nonlocal iniciou
            if estourou:
                return  # descarta o erro genérico do framework, respondemos 413 abaixo
            iniciou = True
            await send(mensagem)

        try:
            await self.app(scope, receber, enviar)
        except Exception:
            if not estourou:
                raise
        if estourou and not iniciou:
            await recusa(scope, receive, send)


class LimitePorIP:
    """Máximo de extrações por minuto por IP. Em memória: vale pra um processo só."""

    def __init__(self, app, rota: str = "/extrair"):
        self.app = app
        self.rota = rota
        self.maximo = int(os.environ.get("LIMITE_POR_MINUTO", "20"))  # 0 desliga
        self.acessos: dict[str, deque[float]] = defaultdict(deque)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] == self.rota and self.maximo > 0:
            agora = time.monotonic()
            if len(self.acessos) > 10_000:  # não deixa o dicionário crescer pra sempre
                self.acessos = defaultdict(
                    deque, {ip: t for ip, t in self.acessos.items() if t and agora - t[-1] < 60}
                )

            ip = (scope.get("client") or ("desconhecido",))[0]
            tempos = self.acessos[ip]
            while tempos and agora - tempos[0] >= 60:
                tempos.popleft()

            if len(tempos) >= self.maximo:
                espera = int(60 - (agora - tempos[0])) + 1
                resposta = JSONResponse(
                    {"detail": "Muitas requisições. Tente de novo em instantes."},
                    429,
                    headers={"Retry-After": str(espera)},
                )
                return await resposta(scope, receive, send)
            tempos.append(agora)

        await self.app(scope, receive, send)
