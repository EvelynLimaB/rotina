"""Gera o dashboard a partir das config entries da integracao.

Lovelace YAML nao templata `entity_id`: cada pessoa precisa do proprio bloco.
Isso era feito a mao e esquecido a cada pessoa nova. Aqui o bloco e derivado
da entry, que e a unica fonte de verdade sobre slug, nome e areas de estudo.

Sem dependencia do Home Assistant:`texto()` recebe as pessoas e devolve YAML.
A escrita em disco e a unica parte com efeito, e ela respeita edicao manual.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any, Callable

import yaml

ARQUIVO = "rotina-dashboard.yaml"
MARCADOR = "# gerado por rotina - nao editar a mao"

# servico logico -> nome do script da casa (quando existir)
SCRIPT_DA_CASA = {
    "agua_registrar": "agua_registrar",
    "agua_desfazer": "agua_desfazer",
    "dente_escovar": "dente_escovar",
    "dente_desfazer": "dente_desfazer",
    "estudo_registrar": "estudo_registrar",
    "estudo_encerrar": "estudo_encerrar",
    "banho_iniciar": "banho_iniciar",
    "banho_encerrar": "banho_encerrar",
    "cabelo_registrar": "registrar_cabelo",
    "banho_registrar": "registrar_banho",
}

# servico -> nome logico usado pela integracao e pelos scripts da casa
ACOES = tuple(SCRIPT_DA_CASA)


RESUMO = """{%- set v = ['unknown', 'unavailable', 'none', ''] -%}
{%- set ua = states('datetime.SLUG_ultima_agua') -%}
{%- set ud = states('datetime.SLUG_ultima_escovada') -%}
{%- set ub = states('datetime.SLUG_ultimo_banho') -%}
Água: {{ 'sem registro' if ua in v else as_timestamp(ua) | timestamp_custom('%H:%M') }} · Dente: {{ 'sem registro' if ud in v else as_timestamp(ud) | timestamp_custom('%d/%m') }} · Banho: {{ 'sem registro' if ub in v else as_timestamp(ub) | timestamp_custom('%d/%m') }}
{%- set bi = states('datetime.SLUG_banho_inicio') -%}
{%- if bi not in v and not bi.startswith('1970') -%}
{%- set bm = ((as_timestamp(now()) - as_timestamp(bi)) / 60) | int -%}
{%- if bm <= 180 %}{{ '\n\n**Banho em andamento** desde ' ~ (as_timestamp(bi) | timestamp_custom('%H:%M')) }}
{%- else %}{{ '\n\n**Banho aberto** desde ' ~ (as_timestamp(bi) | timestamp_custom('%d/%m %H:%M')) ~ ' — *Saí do banho* fecha com a duração padrão.' }}
{%- endif -%}
{%- endif -%}
{%- set ea = states('text.SLUG_estudo_area_ativa') -%}
{%- set ei = states('datetime.SLUG_estudo_inicio') -%}
{%- if ea not in v and ei not in v and not ei.startswith('1970') -%}
{%- set em = ((as_timestamp(now()) - as_timestamp(ei)) / 60) | int -%}
{%- if em <= 600 %}{{ '\n\n**Estudo em andamento** desde ' ~ (as_timestamp(ei) | timestamp_custom('%H:%M')) }}
{%- else %}{{ '\n\n**Estudo aberto** desde ' ~ (as_timestamp(ei) | timestamp_custom('%d/%m %H:%M')) ~ ' — *Terminei* fecha a sessão.' }}
{%- endif -%}
{%- endif -%}"""

NOTA_BANHO = (
    "**Banho rápido** registra um banho que **terminou agora**, com "
    "{{ states('number.SLUG_duracao_banho') | int }} min — não abre cronômetro. "
    "Para medir a duração de verdade, use *Entrei no banho* e *Saí do banho*."
)

RESUMO_DESENHO = """{% set v = ['unknown', 'unavailable', 'none', ''] %}
{%- set m = states('number.SLUG_desenho_minutos_hoje') | int(0) -%}
Hoje: **{{ m // 60 }} h {{ '%02d' % (m % 60) }} min**
{%- set r = states('input_datetime.SLUG_desenho_resumo') -%}
{%- if r not in v %} · resumo na agenda às {{ r[0:5] }}{% endif %}"""


def acao_padrao(nome: str) -> str:
    """Sem script da casa, o botao chama o servico da integracao."""
    return f"rotina.{nome}"


def rotulo(area: str) -> str:
    return area.replace("_", " ").strip().capitalize()


def _botao(
    nome: str,
    icone: str,
    acao: str,
    slug: str,
    entidade: str | None = None,
    confirmar: str | None = None,
) -> dict[str, Any]:
    card: dict[str, Any] = {
        "type": "button",
        "name": nome,
        "icon": icone,
        "icon_height": "60px",
    }
    if entidade:
        # mostra o valor atual no proprio botao: menos olhar para a linha de baixo
        card["entity"] = entidade
        card["show_state"] = True
    if confirmar:
        card["confirmation"] = {"text": confirmar}
    card["tap_action"] = {
        "action": "perform-action",
        "perform_action": acao,
        "data": {"pessoa": slug},
    }
    return card


def _grade(*botoes: dict[str, Any]) -> dict[str, Any]:
    return {"type": "grid", "columns": 2, "square": False, "cards": list(botoes)}


def _entidades(
    entities: list[dict[str, str]], titulo: str | None = None
) -> dict[str, Any]:
    card: dict[str, Any] = {
        "type": "entities",
        "show_header_toggle": False,
        "entities": entities,
    }
    if titulo:
        card["title"] = titulo
    return card


def _ent(entity: str, nome: str, icone: str | None = None) -> dict[str, str]:
    linha = {"entity": entity, "name": nome}
    if icone:
        linha["icon"] = icone
    return linha


def bloco(
    slug: str,
    nome: str,
    areas: list[str],
    user_id: str | None = None,
    hora_banho: bool = False,
    acao: Callable[[str], str] = acao_padrao,
) -> dict[str, Any]:
    """Um bloco completo de rotina para uma pessoa.

    `hora_banho` existe porque `input_datetime.<slug>_hora_banho` e helper de
    YAML: a integracao nao pode cria-lo. Sem ele, a linha e omitida em vez de
    aparecer como entidade inexistente.

    `acao` decide o destino dos botoes: `script.<nome>` quando a casa tem o
    script (a logica local), senao `rotina.<nome>` (a integracao).
    """
    p = slug
    resumo = RESUMO.replace("SLUG", p)
    nota_banho = NOTA_BANHO.replace("SLUG", p)
    resumo_desenho = RESUMO_DESENHO.replace("SLUG", p)

    ajustes = [
        _ent(f"number.{p}_meta_agua", "Meta base (ml)", "mdi:target"),
        _ent(f"number.{p}_agua_copo", "Tamanho do copo (ml)", "mdi:cup"),
        _ent(f"number.{p}_intervalo_cabelo", "Intervalo do cabelo (dias)", "mdi:calendar-range"),
    ]
    if hora_banho:
        ajustes.append(
            _ent(
                f"input_datetime.{p}_hora_banho",
                "Horário do banho",
                "mdi:clock-time-four-outline",
            )
        )

    cards: list[dict[str, Any]] = [
        {"type": "heading", "heading": nome, "heading_style": "title", "icon": "mdi:account"},
        {"type": "heading", "heading": "Agora", "icon": "mdi:clock-outline"},
        {"type": "markdown", "content": resumo},
        {"type": "heading", "heading": "Água", "icon": "mdi:water"},
        _grade(
            _botao(
                "Bebi um copo", "mdi:cup-water", acao("agua_registrar"), p,
                entidade=f"sensor.{p}_agua_hoje",
            ),
            _botao(
                "Desfazer copo", "mdi:undo", acao("agua_desfazer"), p,
                confirmar="Desfazer o último copo?",
            ),
        ),
        _entidades(
            [
                _ent(f"sensor.{p}_agua_hoje", "Hoje", "mdi:cup-water"),
                _ent(f"sensor.{p}_meta_agua_hoje", "Meta de hoje", "mdi:target"),
            ]
        ),
        {"type": "heading", "heading": "Dente", "icon": "mdi:tooth"},
        _grade(
            _botao(
                "Escovei", "mdi:toothbrush", acao("dente_escovar"), p,
                entidade=f"sensor.{p}_dente_hoje",
            ),
            _botao(
                "Desfazer escovação", "mdi:undo", acao("dente_desfazer"), p,
                confirmar="Desfazer a última escovação?",
            ),
        ),
        _entidades(
            [
                _ent(f"sensor.{p}_dente_hoje", "Hoje", "mdi:toothbrush"),
                _ent(f"sensor.{p}_corrente_dente", "Corrente", "mdi:fire"),
                _ent(f"sensor.{p}_recorde_dente", "Recorde", "mdi:trophy"),
                _ent(f"sensor.{p}_folgas_usadas_semana", "Folgas esta semana", "mdi:calendar-check"),
            ]
        ),
        {"type": "heading", "heading": "Estudo", "icon": "mdi:book-open-variant"},        _entidades([_ent(f"select.{p}_estudo_area", "Área", "mdi:shape")]),
        _grade(
            _botao(
                "Comecei", "mdi:play-circle-outline", acao("estudo_registrar"), p,
                entidade=f"sensor.{p}_estudo_semana",
            ),
            _botao("Terminei", "mdi:stop-circle-outline", acao("estudo_encerrar"), p),
        ),
        {
            "type": "markdown",
            "content": "{{ states('sensor.%s_estudo_relatorio') }}" % p,
        },
        {"type": "heading", "heading": "Desenho", "icon": "mdi:palette"},
        _grade(
            _botao("Comecei a desenhar", "mdi:palette", acao("desenho_iniciar"), p),
            _botao("Parei de desenhar", "mdi:stop", acao("desenho_encerrar"), p),
        ),
        {"type": "markdown", "content": resumo_desenho},
        _entidades(
            [_ent(f"datetime.{p}_desenho_ultima", "Último desenho", "mdi:palette-outline")]
        ),
        {"type": "heading", "heading": "Banho", "icon": "mdi:shower"},
        _grade(
            _botao("Entrei no banho", "mdi:shower-head", acao("banho_iniciar"), p),
            _botao("Saí do banho", "mdi:shower", acao("banho_encerrar"), p),
            _botao("Banho rápido", "mdi:water-sync", acao("banho_registrar"), p),
            _botao("Lavei o cabelo", "mdi:hair-dryer", acao("cabelo_registrar"), p),
        ),
        {"type": "markdown", "content": nota_banho},
        _entidades(
            [
                _ent(f"datetime.{p}_ultimo_banho", "Último banho", "mdi:shower"),
                _ent(f"datetime.{p}_ultimo_cabelo", "Último cabelo", "mdi:hair-dryer"),
            ]
        ),
        {"type": "heading", "heading": "Ajustes", "icon": "mdi:tune-variant"},
        _entidades(ajustes, "Ajustes"),
        {"type": "heading", "heading": "Histórico", "icon": "mdi:chart-line"},
        {
            "type": "history-graph",
            "title": "Últimos 7 dias",
            "hours_to_show": 168,
            "entities": [
                {"entity": f"sensor.{p}_agua_hoje", "name": "Água (ml)"},
                {"entity": f"sensor.{p}_dente_hoje", "name": "Escovações"},
            ],
        },
        _entidades(
            [_ent(f"sensor.{p}_estudo_total", "Total", "mdi:sigma")]
            + [
                _ent(f"number.{p}_estudo_area_{a}_total", rotulo(a), "mdi:bookmark")
                for a in areas
            ],
            "Acumulado (nunca diminui)",
        ),
        _entidades(
            [_ent(f"sensor.{p}_estudo_semana", "Total", "mdi:sigma")]
            + [
                _ent(f"number.{p}_estudo_area_{a}_semana", rotulo(a), "mdi:bookmark-outline")
                for a in areas
            ],
            "Esta semana",
        ),
    ]

    card: dict[str, Any] = {"type": "vertical-stack"}
    if user_id:
        card["visibility"] = [{"condition": "user", "users": [user_id]}]
    card["cards"] = cards
    return card


def gerar(
    pessoas: list[dict[str, Any]], acao: Callable[[str], str] = acao_padrao
) -> dict[str, Any]:
    return {
        "views": [
            {
                "title": "Rotina",
                "path": "rotina",
                "icon": "mdi:water-outline",
                "cards": [bloco(**pessoa, acao=acao) for pessoa in pessoas],
            }
        ]
    }


def texto(
    pessoas: list[dict[str, Any]], acao: Callable[[str], str] = acao_padrao
) -> str:
    corpo = yaml.safe_dump(
        gerar(pessoas, acao),
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=4096,
    )
    return f"{MARCADOR}\n{corpo}"


def e_gerado(conteudo: str) -> bool:
    return conteudo.startswith(MARCADOR)


def aplicar(caminho: str, conteudo: str) -> str:
    """Escreve o dashboard se ele for gerado (ou nao existir).

    Devolve: `criado`, `escrito`, `igual` ou `preservado`.
    Arquivo sem o marcador e tratado como edicao manual: nao se toca nele.
    """
    arquivo = Path(caminho)
    existia = arquivo.exists()
    if existia:
        atual = arquivo.read_text(encoding="utf-8")
        if not e_gerado(atual):
            return "preservado"
        if atual == conteudo:
            return "igual"
    temporario = arquivo.with_name(f"{arquivo.name}.{uuid.uuid4().hex}.tmp")
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    temporario.write_text(conteudo, encoding="utf-8")
    os.replace(temporario, arquivo)
    return "escrito" if existia else "criado"
