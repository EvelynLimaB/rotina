"""Funcoes puras da rotina. Sem imports do Home Assistant: testaveis isoladas."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta


def dia_logico(agora: datetime, hora: int, minuto: int) -> tuple[date, datetime]:
    """Dia a que um toque pertence, com corte configuravel (ex: 04:00).

    O corte devolvido e sempre <= agora. Sem isso, entre 00:00 e a hora de corte
    o corte ficava no futuro e todo toque era tratado como "primeiro do dia".
    """
    corte = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    if agora < corte:
        return (agora - timedelta(days=1)).date(), corte - timedelta(days=1)
    return agora.date(), corte


def novo_agua(copo: float, atual: float, dia_anterior: date | None, dia: date) -> float:
    """Primeiro copo do dia zera o contador; os seguintes somam."""
    if dia_anterior is None or dia_anterior != dia:
        return copo
    return atual + copo


def minutos_entre(inicio: datetime, fim: datetime) -> int:
    return int(round((fim - inicio).total_seconds() / 60))


def minutos_sessao(inicio: datetime, fim: datetime) -> int:
    """Sessao acima de 10 h e esquecimento: vale 0, mas a sessao ainda fecha."""
    minutos = minutos_entre(inicio, fim)
    if minutos < 0 or minutos > 600:
        return 0
    return minutos


def decidir_corrente(
    corrente: int, recorde: int, usadas: int, lacuna: int
) -> tuple[int, int, int, bool]:
    """Corrente com folga semanal.

    Retorna (nova_corrente, folgas_usadas, recorde, quebrou).
    `lacuna` e o numero de dias pulados entre o ultimo dia e hoje.
    """
    quebrou = lacuna > 0 and lacuna > (1 - usadas)
    nova = 1 if quebrou else corrente + 1
    folgas = usadas + lacuna if (lacuna > 0 and lacuna <= (1 - usadas)) else usadas
    recorde_novo = max(recorde, corrente, nova)
    return nova, folgas, recorde_novo, quebrou


def normalizar_areas(valor) -> list[str]:
    """Temas de estudo (lista ou texto separado por virgula) -> chaves seguras.

    O nome da area vira parte do entity_id (`number.<slug>_estudo_area_<area>_...`)
    e do painel; espaco, acento, maiuscula ou pontuacao quebrariam os dois. Aqui
    "Ingles, Programacao de jogos" ou ["Inglês", "Programação de jogos"] vira
    ["ingles", "programacao_de_jogos"].
    """
    if isinstance(valor, (list, tuple, set)):
        partes = [str(v) for v in valor]
    else:
        partes = str(valor or "").split(",")
    vistas: list[str] = []
    for parte in partes:
        base = (
            unicodedata.normalize("NFKD", parte)
            .encode("ascii", "ignore")
            .decode("ascii")
            .lower()
        )
        area = re.sub(r"[^a-z0-9]+", "_", base).strip("_")[:40]
        if area and area not in vistas:
            vistas.append(area)
    return vistas


def areas_de_chaves(chaves) -> list[str]:
    """Extrai nomes de area de chaves como 'estudo_area_rust_semana'."""
    prefixo, sufixo = "estudo_area_", "_semana"
    return [
        c[len(prefixo) : -len(sufixo)]
        for c in chaves
        if c.startswith(prefixo) and c.endswith(sufixo)
    ]
