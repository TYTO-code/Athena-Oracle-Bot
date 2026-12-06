"""Quando a Atena pede ajuda ao Conselho (push no app, `agent_error`).

Regra pura: um ciclo isolado que falha é ruído (o Discord oscila); só a SEGUNDA falha seguida vira
aviso. Depois do aviso, a Atena se cala por uma hora para não repetir o mesmo problema. Um ciclo
bom zera a contagem. A referência (`atena:<tarefa>:<hora UTC>`) torna o envio idempotente na API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

FALHAS_SEGUIDAS_PARA_AVISAR = 2
SILENCIO_APOS_AVISO_SEGUNDOS = 3600


@dataclass(slots=True)
class MonitorDeFalhas:
    tarefa: str
    limite: int = FALHAS_SEGUIDAS_PARA_AVISAR
    silencio: float = SILENCIO_APOS_AVISO_SEGUNDOS
    _seguidas: int = 0
    _ultimo_aviso: float | None = field(default=None, repr=False)

    def registrar(self, falhou: bool, agora: float) -> str | None:
        """Devolve a referência do aviso a enviar agora, ou `None`."""
        if not falhou:
            self._seguidas = 0
            return None
        self._seguidas += 1
        if self._seguidas < self.limite:
            return None
        if self._ultimo_aviso is not None and agora - self._ultimo_aviso < self.silencio:
            return None
        self._ultimo_aviso = agora
        hora = datetime.fromtimestamp(agora, UTC).strftime("%Y%m%dT%H")
        return f"atena:{self.tarefa}:{hora}"
