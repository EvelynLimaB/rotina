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


def acao_padrao(nome: str) -> str:
    """Sem script da casa, o botao chama o servico da integracao."""
    return f"rotina.{nome}"


def rotulo(area: str) -> str:
    return area.replace("_", " ").strip().capitalize()


def _botao(nome: str, icone: str, acao: str, slug: str) -> dict[str, Any]:
    return {
        "type": "button",
        "name": nome,
        "icon": icone,
        "icon_height": "60px",
        "tap_action": {
            "action": "perform-action",
            "perform_action": acao,
            "data": {"pessoa": slug},
        },
    }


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


def _ent(entity: str, nome: str) -> dict[str, str]:
    return {"entity": entity, "name": nome}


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
    banho = [
        _ent(f"datetime.{p}_ultimo_banho", "Último banho"),
        _ent(f"datetime.{p}_ultimo_cabelo", "Último cabelo"),
        _ent(f"number.{p}_duracao_banho", "Duração (min)"),
    ]
    if hora_banho:
        banho.append(_ent(f"input_datetime.{p}_hora_banho", "Horário do banho"))
    banho.append(_ent(f"number.{p}_intervalo_cabelo", "Intervalo do cabelo (dias)"))

    cards: list[dict[str, Any]] = [
        {"type": "heading", "heading": nome, "heading_style": "title"},
        {"type": "heading", "heading": "Água"},
        _grade(
            _botao("+ 1 copo", "mdi:cup-water", acao("agua_registrar"), p),
            _botao("Desfazer", "mdi:undo", acao("agua_desfazer"), p),
        ),
        _entidades(
            [
                _ent(f"sensor.{p}_agua_hoje", "Hoje"),
                _ent(f"sensor.{p}_meta_agua_hoje", "Meta de hoje"),
                _ent(f"number.{p}_meta_agua", "Base"),
                _ent(f"number.{p}_agua_copo", "Copo"),
                _ent(f"datetime.{p}_agua_dia", "Dia"),
            ]
        ),
        {
            "type": "history-graph",
            "title": "Últimos 7 dias",
            "hours_to_show": 168,
            "entities": [{"entity": f"sensor.{p}_agua_hoje"}],
        },
        {"type": "heading", "heading": "Dente"},
        _grade(
            _botao("Escovei", "mdi:toothbrush", acao("dente_escovar"), p),
            _botao("Desfazer", "mdi:undo", acao("dente_desfazer"), p),
        ),
        _entidades(
            [
                _ent(f"sensor.{p}_dente_hoje", "Hoje"),
                _ent(f"datetime.{p}_ultima_escovada", "Última escovada"),
                _ent(f"sensor.{p}_corrente_dente", "Corrente"),
                _ent(f"sensor.{p}_recorde_dente", "Recorde"),
                _ent(f"sensor.{p}_recuperacao_dente", "Última recuperação"),
                _ent(f"sensor.{p}_folgas_usadas_semana", "Folgas esta semana"),
            ]
        ),
        {"type": "heading", "heading": "Estudo"},
        _entidades([_ent(f"select.{p}_estudo_area", "Área")]),
        _grade(
            _botao("Comecei", "mdi:book-open-variant", acao("estudo_registrar"), p),
            _botao("Terminei", "mdi:timer-check-outline", acao("estudo_encerrar"), p),
        ),
        {
            "type": "markdown",
            "content": "{{ states('sensor.%s_estudo_relatorio') }}" % p,
        },
        _entidades(
            [_ent(f"sensor.{p}_estudo_total", "Total")]
            + [
                _ent(f"number.{p}_estudo_area_{a}_total", rotulo(a))
                for a in areas
            ],
            "Acumulado (nunca diminui)",
        ),
        _entidades(
            [_ent(f"sensor.{p}_estudo_semana", "Total")]
            + [
                _ent(f"number.{p}_estudo_area_{a}_semana", rotulo(a))
                for a in areas
            ],
            "Esta semana",
        ),
        {"type": "heading", "heading": "Banho"},
        _grade(
            _botao("Entrei no banho", "mdi:shower-head", acao("banho_iniciar"), p),
            _botao("Saí do banho", "mdi:shower", acao("banho_encerrar"), p),
            _botao("Lavei o cabelo", "mdi:shampoo", acao("cabelo_registrar"), p),
            _botao("Banho agora", "mdi:water-sync", acao("banho_registrar"), p),
        ),
        _entidades(banho),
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
