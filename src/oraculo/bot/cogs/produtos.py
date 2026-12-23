"""`/produtos` — assistente de vendas da TYTO no Discord.

Só repassa a pergunta à TYTO.club-API, que decide se a IA responde (variável de ambiente,
chave do provedor e botão do Rex) e aplica os guardrails: fala apenas dos produtos da TYTO.
Com a IA desligada, o comando aponta para a página de produtos, como era antes. Resposta efêmera.
"""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from oraculo.bot import embeds
from oraculo.bot.permissions import requer
from oraculo.domain.errors import IntegracaoIndisponivelError
from oraculo.domain.permissions import Acao
from oraculo.integrations.vendas_api import FonteVendas, criar_fonte_vendas

PAGINA_PRODUTOS = "https://club.tytocode.com.br/produtos"
LIMITE_DESCRICAO_EMBED = 1800
TEXTO_DESLIGADO = (
    "O assistente de produtos está desligado no momento. "
    f"Veja o catálogo da TYTO em {PAGINA_PRODUTOS}."
)


class ProdutosCog(commands.Cog):
    def __init__(self, bot: commands.Bot, fonte: FonteVendas | None = None) -> None:
        self.bot = bot
        self._fonte = fonte if fonte is not None else criar_fonte_vendas()

    @app_commands.command(
        name="produtos",
        description="Pergunte sobre os produtos da TYTO: o que fazem, planos e sua compra.",
    )
    @app_commands.describe(pergunta="O que você quer saber sobre os produtos?")
    @requer(Acao.CONSULTAR_PRODUTOS, efemero=True)
    async def produtos(
        self, interaction: discord.Interaction, pergunta: app_commands.Range[str, 3, 600]
    ) -> None:
        if self._fonte is None:
            await interaction.followup.send(embed=embeds.erro(TEXTO_DESLIGADO), ephemeral=True)
            return
        try:
            resposta = await self._fonte.perguntar(
                interaction.user.id, pergunta, f"discord:{interaction.channel_id}"
            )
        except IntegracaoIndisponivelError:
            await interaction.followup.send(
                embed=embeds.erro(
                    "Não consegui falar com a plataforma agora. Tente de novo em instantes."
                ),
                ephemeral=True,
            )
            return
        if resposta.modo != "llm" or resposta.texto is None:
            await interaction.followup.send(embed=embeds.erro(TEXTO_DESLIGADO), ephemeral=True)
            return
        texto = resposta.texto[:LIMITE_DESCRICAO_EMBED]
        if resposta.pediu_humano:
            texto += "\n\nJá avisei a nossa equipe; alguém continua o atendimento com você."
        embed = discord.Embed(
            title="🦉 Atena · Produtos TYTO", description=texto, color=discord.Color.gold()
        )
        # Sem menção em massa mesmo que o texto traga @everyone.
        await interaction.followup.send(
            embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ProdutosCog(bot))
