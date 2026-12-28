"""Cliente da TYTO.club-API para o gerente dos projetos (docs/GERENTE_PLANO.md).

A API decide tudo (o que sai, para quem, quando, e o que cada pessoa pode ver); a Atena só busca
e entrega. Autenticação serviço-a-serviço pelo cabeçalho `X-Service-Key` (mesma chave de
`ATHENA_SERVICE_KEY` na API). A identidade de quem pergunta vai como o ID do Discord de quem
rodou o comando — a API resolve o usuário e aplica a matriz de permissão no servidor.

Nada aqui escreve dado da plataforma (RN-021): a única escrita é confirmar a entrega de uma
mensagem da fila do próprio gerente.
"""

from __future__ import annotations

from typing import Any, Protocol

import httpx

from oraculo.config import Settings, get_settings
from oraculo.domain.errors import IntegracaoIndisponivelError
from oraculo.logging_config import get_logger

log = get_logger(__name__)


class FonteGerente(Protocol):
    """Porta trocável por um dublê em teste."""

    async def fila(self, limite: int = 20) -> list[dict[str, Any]]: ...

    async def confirmar(self, item_id: str, status: str) -> None: ...

    async def consultar(self, recurso: str, discord_id: int, **params: str) -> dict[str, Any]: ...

    async def destino_alertas(self) -> list[int]: ...

    async def emitir_codigo_vinculo(self, discord_id: int) -> dict[str, Any]: ...

    async def avisar_conselho(
        self, tipo: str, referencia: str, resumo: str = "", **extra: str
    ) -> dict[str, Any]: ...


class ClienteGerenteApi:
    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or get_settings()
        if not cfg.gerente_habilitado:
            raise IntegracaoIndisponivelError(
                "TYTO.club-API", "ORACULO_TYTO_API_URL/ORACULO_TYTO_API_SERVICE_KEY não definidas."
            )
        self._base = str(cfg.tyto_api_url).rstrip("/") + "/api/internal/gerente"
        self._headers = {"X-Service-Key": str(cfg.tyto_api_service_key)}
        self._raiz = str(cfg.tyto_api_url).rstrip("/") + "/api/internal"
        self._timeout = cfg.tyto_api_timeout

    async def _pedir(
        self, metodo: str, caminho: str, base: str | None = None, **kwargs: Any
    ) -> Any:
        try:
            async with httpx.AsyncClient(timeout=self._timeout, headers=self._headers) as cliente:
                resposta = await cliente.request(metodo, (base or self._base) + caminho, **kwargs)
        except httpx.HTTPError as exc:
            log.warning("TYTO.club-API indisponível: %s", exc)
            raise IntegracaoIndisponivelError(
                "TYTO.club-API", "sem resposta da plataforma."
            ) from exc

        if resposta.status_code == 404 and caminho.startswith("/eu"):
            # Ninguém com este ID do Discord no site (ou dois perfis com o mesmo ID).
            return {"vinculado": False}
        if resposta.status_code >= 400:
            log.warning("TYTO.club-API respondeu %s em %s", resposta.status_code, caminho)
            raise IntegracaoIndisponivelError(
                "TYTO.club-API", f"a plataforma respondeu HTTP {resposta.status_code}."
            )
        corpo = resposta.json()
        return corpo.get("data", corpo) if isinstance(corpo, dict) else corpo

    async def fila(self, limite: int = 20) -> list[dict[str, Any]]:
        dados = await self._pedir("GET", "/outbox", params={"limit": limite})
        return list(dados or [])

    async def confirmar(self, item_id: str, status: str) -> None:
        await self._pedir("POST", f"/outbox/{item_id}/ack", json={"status": status})

    async def consultar(self, recurso: str, discord_id: int, **params: str) -> dict[str, Any]:
        """`recurso`: eu, status, missoes, projetos ou projetos/<id>/retrato (filtrado pela API)."""
        if recurso.startswith("gemeo/"):
            # Gêmeo Digital: só o próprio e o agregado do líder; a API recusa o resto.
            caminho = "/eu" if recurso == "gemeo/eu" else "/" + recurso.removeprefix("gemeo/")
            dados = await self._pedir(
                "GET",
                caminho,
                base=self._raiz + "/gemeos",
                params={"discordId": str(discord_id), **params},
            )
            return dict(dados or {})
        caminho = "/eu" if recurso == "eu" else f"/eu/{recurso}"
        dados = await self._pedir("GET", caminho, params={"discordId": str(discord_id), **params})
        if recurso.endswith("/retrato") and dados.get("vinculado") is False:
            # 404 do retrato = sem cadastro ou sem acesso: a API não distingue, de propósito.
            return {"encontrado": False}
        return dict(dados or {})

    async def emitir_codigo_vinculo(self, discord_id: int) -> dict[str, Any]:
        """Código de pareamento do Discord com o perfil do site (`POST /api/internal/gerente/vincular`).

        O ID é o de quem rodou o comando; quem prova a posse é o Discord. A API só grava o vínculo
        se o membro, logado no site, informar o código (10 minutos, uso único).
        """
        dados = await self._pedir("POST", "/vincular", params={"discordId": str(discord_id)})
        return dict(dados or {})

    async def destino_alertas(self) -> list[int]:
        """ID do Discord de quem tem o cargo de Rex hoje (quem recebe os alertas de operação)."""
        dados = await self._pedir("GET", "/alertas/destino")
        brutos = dados.get("discordIds", []) if isinstance(dados, dict) else []
        return [int(v) for v in brutos if str(v).isdigit()]

    async def avisar_conselho(
        self, tipo: str, referencia: str, resumo: str = "", **extra: str
    ) -> dict[str, Any]:
        """Push no app dos Conselheiros (`POST /api/internal/agent-alerts`).

        Quem recebe é decidido pela API pelo CARGO; aqui não existe destinatário. `tipo` ∈
        {human_handoff, sale_opportunity, payment_issue, agent_error}; `referencia` torna o envio
        idempotente; `resumo` é curto e sem dado pessoal; `extra`: projectId/countryCode/dryRun.
        A API recusa (503) enquanto AGENT_ALERTS_ENABLED não estiver ligado.
        """
        corpo: dict[str, Any] = {
            "agent": "atena",
            "kind": tipo,
            "referenceId": referencia,
            "summary": resumo,
            **extra,
        }
        dados = await self._pedir("POST", "/agent-alerts", base=self._raiz, json=corpo)
        return dict(dados or {})


def criar_fonte_gerente(settings: Settings | None = None) -> FonteGerente | None:
    cfg = settings or get_settings()
    return ClienteGerenteApi(cfg) if cfg.gerente_habilitado else None
