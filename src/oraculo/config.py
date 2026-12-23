"""Configuração da aplicação a partir de variáveis de ambiente.

TD-001 / RNF-003 — nenhum segredo é lido do código-fonte: tudo vem de `.env`
(carregado por `pydantic-settings`) ou do ambiente do container.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "staging", "production"]

log = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Todas as configurações do Bot Oráculo, prefixadas com `ORACULO_`."""

    model_config = SettingsConfigDict(
        env_prefix="ORACULO_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Aplicação -----------------------------------------------------------
    env: Environment = "development"
    log_level: str = "INFO"
    run_bot: bool = True
    run_api: bool = True
    #: Teto de tempo para o CORPO de qualquer slash command (banco, Firestore,
    #: cache…), aplicado por `bot/permissions.py:requer`. Maior que
    #: `llm_timeout_segundos` de propósito: é uma rede de segurança geral, não
    #: o timeout específico (e com mensagem melhor) de `/perguntar` — esse
    #: dispara primeiro no caminho comum.
    comando_timeout_segundos: float = 45.0

    # --- Discord (RF-001) ----------------------------------------------------
    discord_token: str | None = None
    # `NoDecode`: o valor cru chega ao validador abaixo em vez de ser lido como JSON.
    discord_guild_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)
    discord_log_channel_id: int | None = None
    #: Canal do banner de boas-vindas (avatar sobre o fundo da TYTO) quando alguém entra no
    #: servidor. Sem ele, a feature fica inerte — é cosmético, sem RN (RN-021 não se aplica: não lê
    #: nem escreve dado da plataforma). Exige o intent privilegiado "Server Members" ligado no
    #: portal de desenvolvedores do Discord (sem ele, `on_member_join` nunca dispara).
    discord_boas_vindas_channel_id: int | None = None

    # --- Comunicados (RF-015 / RN-018) ---------------------------------------
    #: Canal padrão dos comunicados oficiais (o `#comunicados` do servidor).
    #: Sem ele, `/comunicar` e `/agendar-comunicado` exigem o canal no comando.
    discord_comunicados_channel_id: int | None = None
    #: De quanto em quanto tempo o publicador procura comunicados vencidos.
    #: 0 desliga o ciclo (comunicados programados deixam de sair sozinhos).
    comunicados_intervalo_segundos: int = 60
    #: Atraso além do qual um comunicado não é mais publicado — se o bot passou
    #: o fim de semana fora do ar, o aviso de sexta não aparece na segunda.
    comunicados_atraso_maximo_horas: float = 6.0

    # --- Banco de dados (TD-002 / ADR-001) -----------------------------------
    database_url: str = "sqlite+aiosqlite:///./data/oraculo.sqlite3"
    db_echo: bool = False

    # --- Cache (US-404 / RNF-001) --------------------------------------------
    redis_url: str | None = None
    ranking_cache_ttl: int = 60

    # --- API / Webhooks (TD-003 / RNF-003) -----------------------------------
    # 0.0.0.0 é exposto pelo container, não pelo host (bind intencional).
    api_host: str = "0.0.0.0"  # noqa: S104 # nosec B104
    api_port: int = 8000
    #: Painel de métricas (`/metrics` Prometheus e `/painel` HTML). Sem token os
    #: dois endpoints nem existem (404): a API é pública, e contagem de membros
    #: e cargos não é informação para qualquer um.
    metricas_token: str | None = None
    #: Endpoint próprio `/webhooks/clickup` (legado, inerte). O webhook real do ClickUp é registrado
    #: e validado pela TYTO.club-API, por projeto (docs/DECISOES.md D8); não é mais exigido.
    clickup_webhook_secret: str | None = None
    webhook_max_skew_seconds: int = 300

    # --- Gerente dos projetos (docs/GERENTE_PLANO.md) ------------------------
    #: URL da TYTO.club-API (ex.: https://api.tyto.club). Sem ela, ou sem a chave, os comandos
    #: de prazos/tasks/status/missões e a entrega de mensagens do gerente ficam desligados.
    tyto_api_url: str | None = None
    #: Mesma chave de `ATHENA_SERVICE_KEY` na API (cabeçalho `X-Service-Key`).
    tyto_api_service_key: str | None = None
    tyto_api_timeout: float = 15.0
    #: Chave do agente de vendas na API (`VENDAS_AGENT_KEY`, cabeçalho `X-Agent-Key`). Sem ela,
    #: `/produtos` avisa que o assistente está desligado. A LLM só liga na API (variável + botão).
    vendas_agent_key: str | None = None
    #: De quanto em quanto tempo buscar mensagens prontas na fila da API. 0 desliga a entrega.
    gerente_entrega_intervalo_minutos: float = 5.0
    #: Canal do destaque de missões abandonadas (M5). Sem ele, o destaque não é publicado.
    gerente_canal_missoes_id: int | None = None

    # --- Alertas do Grafana por DM (D15) ----------------------------------------
    #: Token que o Grafana manda em `Authorization: Bearer` ao chamar `/webhooks/grafana`.
    #: Vazio = rota desligada (404).
    grafana_webhook_token: str | None = None
    #: ID do Discord de quem recebe os alertas por DM (Dayvid). Só uma pessoa, de propósito.
    alertas_discord_id: int | None = None

    # --- Google Agenda (RN-009 / RF-011) -------------------------------------
    google_enabled: bool = False
    google_calendar_id: str = "primary"
    google_credentials_file: Path | None = None
    google_timezone: str = "America/Sao_Paulo"
    #: US-305 (Google → bot) — de quanto em quanto tempo buscar no calendário o
    #: que foi alterado ou apagado direto no Google. 0 desliga esse sentido.
    google_sync_intervalo_minutos: float = 15.0

    # --- Plataforma de membros (Firebase) ------------------------------------
    #: Sem `project_id` a integração fica inerte — nada é consultado.
    firebase_project_id: str | None = None
    #: Arquivo JSON da service account. Se vazio, cai no
    #: ORACULO_GOOGLE_CREDENTIALS_FILE e, por último, no Application Default
    #: Credentials do ambiente. Use uma conta **somente leitura**
    #: (`roles/datastore.viewer`): o bot nunca grava na plataforma (RN-021).
    firebase_credentials_file: Path | None = None
    #: O mesmo JSON, inline (para deploys sem disco). Tem precedência sobre o arquivo.
    firebase_credentials_json: str | None = None
    #: Coleção do Firestore com os membros (na TYTO.club: `users`).
    firebase_colecao: str = "users"
    #: Coleção dos projetos do site, com o mapa `members: {uid: papel}` (D4 em docs/DECISOES.md).
    #: É a fonte de quem participa de qual projeto; vazio desliga e volta ao formato antigo.
    firebase_colecao_projetos: str = "project_stats"
    #: Mapeia campo interno → campo do documento. Ver `MAPA_PADRAO_FIREBASE`.
    # `NoDecode`: evita que pydantic-settings tente fazer json.loads() do valor
    # cru antes de `_ignorar_vazios` rodar — um `.env`/variável de ambiente com
    # `ORACULO_FIREBASE_CAMPOS=` (vazio) derrubava o processo no boot.
    firebase_campos: Annotated[dict[str, str], NoDecode] = Field(default_factory=dict)
    #: Busca apenas os campos mapeados (evita baixar fotos em base64).
    #: Desligue só para diagnosticar o formato do documento.
    firebase_projecao: bool = True
    firebase_pagina_tamanho: int = 300
    firebase_timeout: float = 30.0
    #: Intervalo do job de sincronização; 0 desliga a execução periódica.
    importacao_intervalo_horas: float = 6.0
    #: Sincroniza uma vez logo após o bot conectar, além do intervalo.
    importacao_ao_iniciar: bool = True

    # --- Pergunta ao Oráculo: LLM + base de projetos (RN-017) ----------------
    #: Chave da API Anthropic. Vazia = `/perguntar` desligado (nada é consultado).
    anthropic_api_key: str | None = None
    #: Modelo mais barato da linha atual (~$1/$5 por milhão de tokens), escolhido
    #: a pedido do clube ("mínimo viável, sem gastar muito"). Pergunta sobre
    #: regulamento é exatamente o caso em que o modelo pequeno se sai bem: o
    #: material vem inteiro no contexto, não é preciso "lembrar" nada. Se as
    #: respostas ficarem rasas em pergunta que cruza documentos, subir para
    #: `claude-sonnet-5` é trocar uma variável — e multiplicar o custo por ~2.
    llm_model: str = "claude-haiku-4-5"
    #: Teto de saída. A chamada não usa raciocínio estendido, então só a resposta
    #: conta, e o embed do Discord corta em ~4096 caracteres (~1.300 tokens em
    #: português): gerar além disso é pagar por texto que ninguém vê.
    llm_max_tokens: int = 1500
    #: Sem isto o SDK usa o padrão de 10 minutos — tempo demais para quem está
    #: esperando uma resposta no Discord. Passado esse prazo, `/perguntar`
    #: responde com erro em vez de deixar a interação travada.
    llm_timeout_segundos: float = 30.0
    #: Teto do custo estimado da API do Claude por dia (UTC), em US$. Chegou nele, `/perguntar`
    #: recusa até o dia seguinte; o Grafana também alerta nesse valor. 0 desliga o freio.
    llm_teto_diario_usd: float = 0.10
    #: Orçamento do mês, em US$: chegou nele, `/perguntar` recusa até o mês seguinte.
    llm_orcamento_mensal_usd: float = 5.0
    #: Acumulado do mês em que o Grafana avisa (antes de bater no orçamento).
    llm_alerta_mensal_usd: float = 4.0
    #: Diretório com os `.md` do regulamento TYTO, dentro da documentação do
    #: próprio bot. Já vem apontado: basta largar os arquivos lá.
    regras_dir: Path | None = Path("docs/regras-tyto")
    #: PostgreSQL **externo** (somente leitura) com os dados dos projetos.
    #: Separado do banco do bot de propósito: credencial e blast radius distintos.
    projetos_database_url: str | None = None
    #: Perguntas por pessoa por hora. Um bot de LLM aberto ao servidor inteiro
    #: sem teto é conta aberta — este é o freio (0 = sem limite).
    pergunta_limite_hora: int = 10
    #: Resposta só de regulamento (quem pergunta não tem projeto no contexto) é reaproveitada
    #: para a mesma pergunta por este tempo, sem nova chamada à IA. 0 desliga.
    pergunta_cache_respostas_segundos: int = 86_400

    # --- E-mail (RF-010) -----------------------------------------------------
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "oraculo@clubetyto.example"

    # --- Backup (RNF-005 / US-402) -------------------------------------------
    backup_enabled: bool = False
    backup_dir: Path = Path("./backups")
    backup_hour_utc: int = 6
    backup_retention_days: int = 14
    #: Cópia fora do disco local (object storage compatível com S3: AWS S3,
    #: Cloudflare R2, Backblaze B2, MinIO, buckets do Railway). Sem bucket, só
    #: o backup local existe. Credenciais pelas variáveis padrão da AWS
    #: (`AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`), nunca no código (TD-001).
    backup_s3_bucket: str | None = None
    backup_s3_prefixo: str = "oraculo/backups/"
    backup_s3_endpoint_url: str | None = None
    backup_s3_regiao: str | None = None
    #: Retenção remota, independente da local — o remoto existe justamente para
    #: guardar mais tempo do que o disco do container.
    backup_s3_retencao_dias: int = 90

    @model_validator(mode="before")
    @classmethod
    def _ignorar_vazios(cls, valores: object) -> object:
        """Trata `CHAVE=` (vazio no `.env`) como "não informado".

        É o formato natural de um `.env` derivado do `.env.example`: a chave fica
        presente e sem valor. Sem isto, campos opcionais numéricos ou de caminho
        receberiam `""` e a aplicação nem sobe.
        """
        if isinstance(valores, dict):
            return {
                chave: valor
                for chave, valor in valores.items()
                if not (isinstance(valor, str) and not valor.strip())
            }
        return valores

    @field_validator("discord_guild_ids", mode="before")
    @classmethod
    def _split_guild_ids(cls, value: object) -> object:
        """Aceita `123,456` (formato natural em `.env`) além de lista JSON.

        Uma entrada não-numérica (variável mal configurada) não derruba o bot
        inteiro no boot: é ignorada com um aviso, e o pior caso é cair na
        sincronização global de comandos (`bot/client.py`), que já é o
        comportamento padrão sem `discord_guild_ids` nenhum.
        """
        if isinstance(value, str):
            ids: list[int] = []
            for part in value.replace(";", ",").split(","):
                part = part.strip()
                if not part:
                    continue
                try:
                    ids.append(int(part))
                except ValueError:
                    log.warning(
                        "ORACULO_DISCORD_GUILD_IDS tem uma entrada não-numérica "
                        "(%r) — ignorando-a.",
                        part,
                    )
            return ids
        return value

    @field_validator("firebase_campos", mode="before")
    @classmethod
    def _parse_firebase_campos(cls, value: object) -> object:
        """Aceita `{}`/JSON válido, string vazia (= nenhum mapeamento) ou já-dict.

        Um valor inválido aqui é só um mapa de *overrides* (o padrão em
        `MAPA_PADRAO_FIREBASE` já cobre o caso comum) — nunca vale a pena
        derrubar o bot inteiro no boot por ele; loga um aviso e cai no `{}`.
        """
        if isinstance(value, str):
            if not value.strip():
                return {}
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                log.warning(
                    "ORACULO_FIREBASE_CAMPOS não é JSON válido (%r) — ignorando, "
                    "usando só o mapa padrão (MAPA_PADRAO_FIREBASE).",
                    value,
                )
                return {}
        return value

    @field_validator("log_level")
    @classmethod
    def _upper_log_level(cls, value: str) -> str:
        return value.upper()

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def plataforma_habilitada(self) -> bool:
        return bool(self.firebase_project_id)

    @property
    def sincronizacao_periodica(self) -> bool:
        return self.plataforma_habilitada and self.importacao_intervalo_horas > 0

    def credenciais_firebase(self) -> Path | None:
        """Arquivo de credenciais a usar, com o fallback documentado acima."""
        return self.firebase_credentials_file or self.google_credentials_file

    @property
    def comunicados_periodicos(self) -> bool:
        """Publicação programada só roda se houver intervalo configurado."""
        return self.comunicados_intervalo_segundos > 0

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host)

    @property
    def llm_habilitado(self) -> bool:
        """Sem chave, `/perguntar` recusa na porta em vez de falhar no meio."""
        return bool(self.anthropic_api_key)

    @property
    def gerente_habilitado(self) -> bool:
        """Comandos e entrega do gerente só existem com URL e chave da TYTO.club-API."""
        return bool(self.tyto_api_url and self.tyto_api_service_key)

    @property
    def vendas_habilitado(self) -> bool:
        return bool(self.tyto_api_url and self.vendas_agent_key)

    @property
    def projetos_habilitado(self) -> bool:
        """Consulta a projetos exige o banco externo; regras TYTO não."""
        return bool(self.projetos_database_url)

    def require_discord_token(self) -> str:
        """Falha cedo e com mensagem clara quando o token não foi provisionado."""
        if not self.discord_token:
            raise RuntimeError(
                "ORACULO_DISCORD_TOKEN ausente. Defina-o no `.env` ou nos secrets "
                "do ambiente (TD-001 / RNF-003)."
            )
        return self.discord_token

    def validate_for_production(self) -> list[str]:
        """Lista pendências de segurança que impedem subir em produção (RNF-003)."""
        problems: list[str] = []
        if not self.discord_token:
            problems.append("ORACULO_DISCORD_TOKEN não definido")
        if bool(self.tyto_api_url) != bool(self.tyto_api_service_key):
            problems.append(
                "ORACULO_TYTO_API_URL e ORACULO_TYTO_API_SERVICE_KEY precisam vir juntas "
                "(gerente dos projetos)"
            )
        if self.tyto_api_url and not self.tyto_api_url.startswith("https://"):
            problems.append("ORACULO_TYTO_API_URL precisa ser https:// em produção")
        if self.database_url.startswith("sqlite"):
            problems.append("SQLite em produção não é suportado pelo ADR-001; use PostgreSQL")
        if self.google_enabled and not self.google_credentials_file:
            problems.append("Google Agenda habilitado sem ORACULO_GOOGLE_CREDENTIALS_FILE")
        return problems


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Instância única de configuração (cacheada por processo)."""
    return Settings()
