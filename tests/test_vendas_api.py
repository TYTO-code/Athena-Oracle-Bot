import json

import httpx
import pytest

from oraculo.config import Settings
from oraculo.domain.errors import IntegracaoIndisponivelError
from oraculo.integrations.vendas_api import ClienteVendasApi, criar_fonte_vendas


def _cfg(**kw) -> Settings:
    base = dict(tyto_api_url="https://api.exemplo.com", vendas_agent_key="k", discord_token="x")
    base.update(kw)
    return Settings(_env_file=None, **base)


async def test_envia_discord_id_e_chave_e_le_resposta():
    visto = {}

    def handler(req: httpx.Request) -> httpx.Response:
        visto["url"] = str(req.url)
        visto["chave"] = req.headers["x-agent-key"]
        visto["corpo"] = json.loads(req.content)
        dados = {"mode": "llm", "reply": "Temos o plano Pro.", "handoff": True}
        return httpx.Response(200, json={"success": True, "data": dados})

    cli = ClienteVendasApi(_cfg(), transporte=httpx.MockTransport(handler))
    r = await cli.perguntar(12345678, "quais planos?", "discord:9")
    assert visto["url"].endswith("/api/internal/vendas/assistente")
    assert visto["chave"] == "k"
    assert visto["corpo"]["channel"] == "discord"
    assert visto["corpo"]["discordId"] == "12345678"
    assert (r.modo, r.texto, r.pediu_humano) == ("llm", "Temos o plano Pro.", True)


async def test_modo_mecanico_nao_tem_texto():
    cli = ClienteVendasApi(
        _cfg(),
        transporte=httpx.MockTransport(
            lambda _r: httpx.Response(
                200, json={"data": {"mode": "mechanical", "reason": "rex_off"}}
            )
        ),
    )
    r = await cli.perguntar(12345678, "oi", "x")
    assert r.modo == "mechanical" and r.texto is None


async def test_erro_http_vira_integracao_indisponivel():
    cli = ClienteVendasApi(_cfg(), transporte=httpx.MockTransport(lambda _r: httpx.Response(503)))
    with pytest.raises(IntegracaoIndisponivelError):
        await cli.perguntar(12345678, "oi", "x")


def test_sem_chave_nao_cria_fonte():
    assert criar_fonte_vendas(_cfg(vendas_agent_key=None)) is None
