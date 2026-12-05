"""Politica da meta semanal de estudo.

Semantica portada de `prototipo/sessoes.py` e `prototipo/retomada.py`.
Nao decide Q2-Q7: tudo que e decisao aberta entra como parametro.

Unidades: `serie` e uma lista de sessoes por semana (inteiros), na ordem do
tempo. `meta` e o numero de sessoes que a semana seguinte pede.
"""
from __future__ import annotations

QUANTIL = 0.6        # Q4: p60/p40 ainda aberta
TETO = 4             # Q2: teto semanal
PISO = 1             # Q3: minimo (meta 0 ainda aberta)
JANELA = 4           # semanas usadas para calcular a meta
RECALIBRAGEM = 3     # Q6/Q7: semanas com sessao antes de voltar a ter meta


def percentil(valores: list[int], q: float) -> int | None:
    """Percentil por ordem estatistica, grosso de proposito (poucas semanas)."""
    if not valores:
        return None
    ordenados = sorted(valores)
    return ordenados[int(round(q * (len(ordenados) - 1)))]


def meta_da_janela(
    janela: list[int],
    anterior: int,
    quantil: float = QUANTIL,
    teto: int = TETO,
    piso: int = PISO,
) -> int:
    """Meta da proxima semana: percentil da janela, limitado por teto/piso.

    O `min(m, anterior + 1)` e escalonamento gradual: a meta nunca sobe mais de
    uma sessao por semana, para nao virar um salto punitivo.
    """
    if not janela:
        return piso
    m = percentil(janela, quantil)
    m = max(piso, min(m, teto))
    m = min(m, anterior + 1)
    return max(piso, m)


def confianca(semanas_usaveis: int, minimo: int = RECALIBRAGEM) -> str:
    """Sem semanas suficientes, o honesto e dizer que ainda nao sabe."""
    return "ok" if semanas_usaveis >= minimo else "ainda nao sei"


def metas_antiga(
    serie: list[int],
    inicio: int = 0,
    janela: int = JANELA,
    quantil: float = QUANTIL,
    teto: int = TETO,
    piso: int = PISO,
) -> dict[int, tuple[int, int]]:
    """ANTIGA: volta com a janela crua; zeros do intervalo entram na conta."""
    anterior = piso
    metas: dict[int, tuple[int, int]] = {}
    for i in range(inicio, len(serie)):
        jan = serie[max(0, i - janela):i]
        m = meta_da_janela(jan, anterior, quantil, teto, piso)
        anterior = m
        metas[i] = (m, sum(1 for x in jan if x == 0))
    return metas


def metas_nova(
    serie: list[int],
    inicio: int = 0,
    janela: int = JANELA,
    recal: int = RECALIBRAGEM,
    quantil: float = QUANTIL,
    teto: int = TETO,
    piso: int = PISO,
) -> dict[int, tuple[int, int]]:
    """NOVA: sem meta ate acumular `recal` semanas COM sessao.

    Suspender e honesto; inventar nao.
    """
    anterior = piso
    metas: dict[int, tuple[int, int]] = {}
    acumuladas = 0
    for i in range(inicio, len(serie)):
        if serie[i] > 0:
            acumuladas += 1
        if acumuladas < recal:
            continue
        jan = serie[max(0, i - janela):i]
        m = meta_da_janela(jan, anterior, quantil, teto, piso)
        anterior = m
        metas[i] = (m, sum(1 for x in jan if x == 0))
    return metas


def metas_exclui(
    serie: list[int],
    gap_ini: int,
    gap_fim: int,
    inicio: int = 0,
    janela: int = JANELA,
    minimo: int = RECALIBRAGEM,
    quantil: float = QUANTIL,
    teto: int = TETO,
    piso: int = PISO,
) -> dict[int, tuple[int, int]]:
    """EXCLUI: semanas de hibernacao nao sao zero, sao ausencia.

    A janela so conta semanas em que a pessoa estava presente. Com menos de
    `minimo` semanas usaveis, nao ha meta - a confianca assume o retorno.
    """
    anterior = piso
    metas: dict[int, tuple[int, int]] = {}
    for i in range(inicio, len(serie)):
        if gap_ini <= i < gap_fim:
            continue
        usaveis = [serie[j] for j in range(i) if not (gap_ini <= j < gap_fim)]
        jan = usaveis[-janela:]
        if len(jan) < minimo:
            continue
        m = meta_da_janela(jan, anterior, quantil, teto, piso)
        anterior = m
        metas[i] = (m, sum(1 for x in jan if x == 0))
    return metas


def avaliar(serie: list[int], metas: dict[int, tuple[int, int]]) -> dict:
    """Falha so conta em semana COM meta. Semana sem meta nao e sucesso."""
    com_meta = falhas = 0
    for i, (m, _) in metas.items():
        if i >= len(serie):
            continue
        com_meta += 1
        if serie[i] < m:
            falhas += 1
    return {
        "semanas_com_meta": com_meta,
        "falhas": falhas,
        "taxa_falha": (falhas / com_meta) if com_meta else None,
    }
