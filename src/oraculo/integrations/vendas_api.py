"""Cliente do assistente de vendas da TYTO.club-API (`POST /api/internal/vendas/assistente`).

A IA mora na API: lá ficam o botão do Rex, os guardrails, os limites e o custo. Aqui só vai a
pergunta de quem usou `/produtos` (o ID do Discord vira HMAC na API) e volta o texto pronto.
Nada da plataforma é escrito (RN-021).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from oraculo.config import Settings, get_settings
from oraculo.domain.errors import IntegracaoIndisponivelError
from oraculo.logging_config import get_logger

log = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class RespostaVendas:
    #: "llm" = o assistente respondeu; "mechanical" = desligado (variável, chave ou botão do Rex)
    #: ou conversa em atendimento humano.
    modo: str
    texto: str | None
    pediu_humano: bool = False


class FonteVendas(Protocol):
    async def perguntar(self, discord_id: int, texto: str, referencia: str) -> RespostaVendas: ...


class ClienteVendasApi:
    def __init__(
        self, settings: Settings | None = None, transporte: httpx.AsyncBaseTransport | None = None
    ) -> None:
        cfg = settings or get_settings()
        if not cfg.vendas_habilitado:
            raise IntegracaoIndisponivelError(
                "TYTO.club-API", "ORACULO_TYTO_API_URL/ORACULO_VENDAS_AGENT_KEY não definidas."
            )
        self._url = str(cfg.tyto_api_url).rstrip("/") + "/api/internal/vendas/assistente"
        self._headers = {"X-Agent-Key": str(cfg.vendas_agent_key)}
        self._timeout = max(cfg.tyto_api_timeout, 30.0)  # a API espera o modelo
        self._transporte = transporte

    async def perguntar(self, discord_id: int, texto: str, referencia: str) -> RespostaVendas:
        corpo = {
            "channel": "discord",
            "discordId": str(discord_id),
            "text": texto,
            "externalRef": referencia,
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, headers=self._headers, transport=self._transporte
            ) as cliente:
                resposta = await cliente.post(self._url, json=corpo)
        except httpx.HTTPError as exc:
            log.warning("Assistente de vendas indisponível: %s", exc)
            raise IntegracaoIndisponivelError(
                "TYTO.club-API", "sem resposta da plataforma."
            ) from exc
        if resposta.status_code >= 400:
            log.warning("Assistente de vendas respondeu %s", resposta.status_code)
            raise IntegracaoIndisponivelError(
                "TYTO.club-API", f"a plataforma respondeu HTTP {resposta.status_code}."
            )
        bruto: Any = resposta.json()
        dados = bruto.get("data", bruto) if isinstance(bruto, dict) else {}
        texto_resposta = dados.get("reply") if isinstance(dados, dict) else None
        modo = dados.get("mode") if isinstance(dados, dict) else None
        return RespostaVendas(
            modo="llm" if modo == "llm" else "mechanical",
            texto=texto_resposta if isinstance(texto_resposta, str) and texto_resposta else None,
            pediu_humano=bool(isinstance(dados, dict) and dados.get("handoff")),
        )


def criar_fonte_vendas(settings: Settings | None = None) -> FonteVendas | None:
    cfg = settings or get_settings()
    return ClienteVendasApi(cfg) if cfg.vendas_habilitado else None
