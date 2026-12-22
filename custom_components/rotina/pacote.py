"""Gera /config/packages/rotina.yaml: helpers e lembretes.

Mesmo principio do dashboard: o que e derivado da config entry nao se edita a
mao. Aqui vive o que a integracao nao consegue criar por API (`input_datetime`
e `automation` nao sao config entries) mas consegue **declarar** em YAML.

Sem pessoa com `notify` configurado, nenhuma automacao e gerada - so os helpers.
"""
from __future__ import annotations

from typing import Any, Callable

import yaml

from .dashboard import acao_padrao

ARQUIVO = "packages/rotina.yaml"
MARCADOR = "# gerado por rotina - nao editar a mao"

JANELA = """{% set h = now().hour %}
{% set ini = states('input_number.rotina_aviso_inicio') | int(8) %}
{% set fim = states('input_number.rotina_aviso_fim') | int(22) %}
{% if ini <= fim %}{{ ini <= h < fim }}{% else %}{{ h >= ini or h < fim }}{% endif %}"""


def _helper(slug: str, campo: str, nome: str, inicial: str) -> dict[str, Any]:
    return {
        f"{slug}_{campo}": {
            "name": f"{nome} - {campo.replace('_', ' ')}",
            "has_date": False,
            "has_time": True,
            "initial": inicial,
        }
    }


def _agua(slug: str, nome: str, notify: str) -> dict[str, Any]:
    return {
        "id": f"rotina_{slug}_lembrete_agua",
        "alias": f"{nome}: lembrete de agua",
        "description": "Avisa quando passa do intervalo desde o ultimo registro.",
        "triggers": [{"trigger": "time_pattern", "minutes": "/10"}],
        "conditions": [
            {"condition": "template", "value_template": JANELA},
            {
                "condition": "template",
                "value_template": (
                    f"{{% set u = states('datetime.{slug}_ultima_agua') %}}"
                    "{% if u in ['unknown', 'unavailable', 'none'] %}false"
                    "{% else %}{{ (as_timestamp(now()) - as_timestamp(u)) > "
                    f"(states('number.{slug}_intervalo_agua') | int(90) * 60) }}}}"
                    "{% endif %}"
                ),
            },
            {
                "condition": "template",
                "value_template": (
                    f"{{% set a = states('datetime.{slug}_ultimo_aviso_agua') %}}"
                    "{% if a in ['unknown', 'unavailable', 'none'] %}true"
                    "{% else %}{{ (as_timestamp(now()) - as_timestamp(a)) > 2700 }}"
                    "{% endif %}"
                ),
            },
        ],
        "actions": [
            {
                "action": "datetime.set_value",
                "target": {"entity_id": f"datetime.{slug}_ultimo_aviso_agua"},
                "data": {"datetime": "{{ now().strftime('%Y-%m-%d %H:%M:%S') }}"},
            },
            {
                "action": f"notify.{notify}",
                "data": {
                    "title": "Agua",
                    "message": (
                        f"{{% set u = states('datetime.{slug}_ultima_agua') %}}"
                        "{% if u in ['unknown', 'unavailable', 'none'] %}Sem registro."
                        "{% elif (as_timestamp(now()) - as_timestamp(u)) > 86400 %}"
                        "Sem registro hoje."
                        "{% else %}Ultima vez: "
                        "{{ as_timestamp(u) | timestamp_custom('%H:%M') }}{% endif %}"
                    ),
                    "data": {
                        "actions": [
                            {"action": f"REGISTRAR_AGUA:{slug}", "title": "Bebi"}
                        ]
                    },
                },
            },
        ],
        "mode": "single",
    }


def _banho(slug: str, nome: str, notify: str) -> dict[str, Any]:
    return {
        "id": f"rotina_{slug}_lembrete_banho",
        "alias": f"{nome}: lembrete de banho",
        "description": "Avisa no horario do banho se ainda nao houver registro hoje.",
        "triggers": [
            {"trigger": "time", "at": f"input_datetime.{slug}_hora_banho"}
        ],
        "conditions": [
            {
                "condition": "template",
                "value_template": (
                    f"{{% set u = states('datetime.{slug}_ultimo_banho') %}}"
                    "{% if u in ['unknown', 'unavailable', 'none'] %}true"
                    "{% else %}{{ as_timestamp(u) | timestamp_custom('%Y-%m-%d')"
                    " != now().strftime('%Y-%m-%d') }}{% endif %}"
                ),
            }
        ],
        "actions": [
            {
                "action": f"notify.{notify}",
                "data": {
                    "title": "Banho",
                    "message": (
                        f"{{% set u = states('datetime.{slug}_ultimo_banho') %}}"
                        "{% if u in ['unknown', 'unavailable', 'none'] %}Sem registro."
                        "{% elif (as_timestamp(now()) - as_timestamp(u)) > 86400 %}"
                        "Sem registro hoje."
                        "{% else %}Ultimo: "
                        "{{ as_timestamp(u) | timestamp_custom('%d/%m %H:%M') }}{% endif %}"
                    ),
                    "data": {
                        "actions": [
                            {"action": f"REGISTRAR_BANHO:{slug}", "title": "Tomei banho"},
                            {
                                "action": f"REGISTRAR_BANHO_CABELO:{slug}",
                                "title": "Banho + cabelo",
                            },
                        ]
                    },
                },
            }
        ],
        "mode": "single",
    }


def _cabelo(slug: str, nome: str, notify: str) -> dict[str, Any]:
    return {
        "id": f"rotina_{slug}_lembrete_cabelo",
        "alias": f"{nome}: lembrete de cabelo",
        "description": "Avisa no horario do banho quando o intervalo de dias e atingido.",
        "triggers": [
            {"trigger": "time", "at": f"input_datetime.{slug}_hora_banho"}
        ],
        "conditions": [
            {
                "condition": "template",
                "value_template": (
                    f"{{% set u = states('datetime.{slug}_ultimo_cabelo') %}}"
                    "{% if u in ['unknown', 'unavailable', 'none'] %}true"
                    "{% else %}{{ (as_timestamp(now()) - as_timestamp(u)) >= "
                    f"(states('number.{slug}_intervalo_cabelo') | int(2) * 86400) }}}}"
                    "{% endif %}"
                ),
            }
        ],
        "actions": [
            {
                "action": f"notify.{notify}",
                "data": {
                    "title": "Cabelo",
                    "message": (
                        f"{{% set u = states('datetime.{slug}_ultimo_cabelo') %}}"
                        "{% if u in ['unknown', 'unavailable', 'none', '']"
                        " or u.startswith('1970') %}Sem registro de lavagem."
                        " Lavar hoje, no banho?"
                        "{% else %}Passaram "
                        f"{{{{ states('number.{slug}_intervalo_cabelo') | int(2) }}}}"
                        " dias. Hoje e dia de lavar o cabelo.{% endif %}"
                    ),
                    "data": {
                        "actions": [
                            {
                                "action": f"REGISTRAR_BANHO_CABELO:{slug}",
                                "title": "Ja lavei",
                            }
                        ]
                    },
                },
            }
        ],
        "mode": "single",
    }


def _dente(slug: str, nome: str, notify: str) -> dict[str, Any]:
    """Avisa no horario do banho se ainda nao houve escovacao hoje."""
    return {
        "id": f"rotina_{slug}_lembrete_dente",
        "alias": f"{nome}: lembrete de escovacao",
        "description": "Avisa no horario do banho se ainda nao houver escovacao hoje.",
        "triggers": [
            {"trigger": "time", "at": f"input_datetime.{slug}_hora_banho"}
        ],
        "conditions": [
            {
                "condition": "template",
                "value_template": (
                    f"{{{{ states('number.{slug}_dente_hoje') | int(0) == 0 }}}}"
                ),
            }
        ],
        "actions": [
            {
                "action": f"notify.{notify}",
                "data": {
                    "title": "Escovacao",
                    "message": "Ainda sem escovacao hoje. Bora escovar os dentes?",
                    "data": {
                        "actions": [
                            {
                                "action": f"REGISTRAR_DENTE:{slug}",
                                "title": "Escovei",
                            }
                        ]
                    },
                },
            }
        ],
        "mode": "single",
    }


def _banho_aberto(slug: str, nome: str, notify: str) -> dict[str, Any]:
    """Avisa quando o banho fica aberto por 2h (esquecimento de fechar)."""
    return {
        "id": f"rotina_{slug}_banho_aberto",
        "alias": f"{nome}: banho aberto ha 2h",
        "description": "Avisa se o banho ficou aberto por 2h sem fechar.",
        "triggers": [
            {
                "trigger": "state",
                "entity_id": f"datetime.{slug}_banho_inicio",
                "for": "02:00:00",
            }
        ],
        "conditions": [
            {
                "condition": "template",
                "value_template": (
                    f"{{% set i = states('datetime.{slug}_banho_inicio') %}}"
                    "{{ i not in ['unknown', 'unavailable', 'none', '']"
                    " and not i.startswith('1970') }}"
                ),
            }
        ],
        "actions": [
            {
                "action": f"notify.{notify}",
                "data": {
                    "title": "Banho",
                    "message": (
                        "Banho aberto ha mais de 2h. Se ja terminou, "
                        "fecha sem registrar."
                    ),
                    "data": {
                        "actions": [
                            {
                                "action": f"BANHO_DESCARTAR:{slug}",
                                "title": "Esqueci - fechar",
                            }
                        ]
                    },
                },
            }
        ],
        "mode": "single",
    }


def _estudo_aberto(slug: str, nome: str, notify: str) -> dict[str, Any]:
    """Avisa quando a sessao de estudo fica aberta por 3h."""
    return {
        "id": f"rotina_{slug}_estudo_aberto",
        "alias": f"{nome}: estudo aberto ha 3h",
        "description": "Avisa se a sessao de estudo ficou aberta por 3h.",
        "triggers": [
            {
                "trigger": "state",
                "entity_id": f"text.{slug}_estudo_area_ativa",
                "for": "03:00:00",
            }
        ],
        "conditions": [
            {
                "condition": "template",
                "value_template": (
                    f"{{% set a = states('text.{slug}_estudo_area_ativa') %}}"
                    "{{ a not in ['unknown', 'unavailable', 'none', ''] }}"
                ),
            }
        ],
        "actions": [
            {
                "action": f"notify.{notify}",
                "data": {
                    "title": "Estudo",
                    "message": (
                        "Estudo aberto ha mais de 3h "
                        f"({{{{ states('text.{slug}_estudo_area_ativa') }}}}). "
                        "Se terminou, toca em Terminei."
                    ),
                    "data": {
                        "actions": [
                            {
                                "action": f"ESTUDO_ENCERRAR:{slug}",
                                "title": "Terminei",
                            }
                        ]
                    },
                },
            }
        ],
        "mode": "single",
    }


def _tratador(acao: Callable[[str], str]) -> dict[str, Any]:
    """Um tratador para todas as pessoas: o botao ja carrega o slug."""
    return {
        "id": "rotina_acao_notificacao",
        "alias": "Rotina: botoes da notificacao",
        "description": "Registra o toque no botao da notificacao (TIPO:slug).",
        "triggers": [
            {"trigger": "event", "event_type": "mobile_app_notification_action"}
        ],
        "actions": [
            {"variables": {"bruto": "{{ trigger.event.data.action }}"}},
            {
                "variables": {
                    "tipo": "{{ bruto.split(':')[0] }}",
                    "pessoa": "{{ bruto.split(':')[1] if ':' in bruto else '' }}",
                }
            },
            {
                "choose": [
                    {
                        "conditions": "{{ tipo == 'REGISTRAR_AGUA' }}",
                        "sequence": [
                            {
                                "action": acao("agua_registrar"),
                                "data": {"pessoa": "{{ pessoa }}"},
                            }
                        ],
                    },
                    {
                        "conditions": "{{ tipo == 'REGISTRAR_BANHO' }}",
                        "sequence": [
                            {
                                "action": acao("banho_registrar"),
                                "data": {"pessoa": "{{ pessoa }}"},
                            }
                        ],
                    },
                    {
                        "conditions": "{{ tipo == 'REGISTRAR_BANHO_CABELO' }}",
                        "sequence": [
                            {
                                "action": acao("cabelo_registrar"),
                                "data": {"pessoa": "{{ pessoa }}"},
                            }
                        ],
                    },
                    {
                        "conditions": "{{ tipo == 'REGISTRAR_DENTE' }}",
                        "sequence": [
                            {
                                "action": acao("dente_escovar"),
                                "data": {"pessoa": "{{ pessoa }}"},
                            }
                        ],
                    },
                    {
                        "conditions": "{{ tipo == 'BANHO_DESCARTAR' }}",
                        "sequence": [
                            {
                                "action": acao("banho_descartar"),
                                "data": {"pessoa": "{{ pessoa }}"},
                            }
                        ],
                    },
                    {
                        "conditions": "{{ tipo == 'ESTUDO_ENCERRAR' }}",
                        "sequence": [
                            {
                                "action": acao("estudo_encerrar"),
                                "data": {"pessoa": "{{ pessoa }}"},
                            }
                        ],
                    },
                ]
            },
        ],
        "mode": "queued",
    }


def _resumo_desenho(slug: str, nome: str) -> dict[str, Any]:
    """Uma linha por dia com o total de desenho, para a agenda."""
    return {
        "id": f"rotina_{slug}_desenho_resumo",
        "alias": f"{nome}: resumo de desenho",
        "description": "Grava o total de desenho do dia na agenda.",
        "triggers": [
            {"trigger": "time", "at": f"input_datetime.{slug}_desenho_resumo"}
        ],
        "actions": [
            {"action": "rotina.desenho_resumo", "data": {"pessoa": slug}}
        ],
        "mode": "single",
    }


def _webhook_desenho(slug: str, nome: str, acao: Callable[[str], str]) -> dict[str, Any]:
    """Recebe um bloco de desenho do app e passa a decisao para a integracao."""
    return {
        "id": f"rotina_{slug}_desenho_webhook",
        "alias": f"{nome}: bloco de desenho (app)",
        "description": "Recebe um bloco do Nanquim e chama rotina.desenho_bloco.",
        "triggers": [
            {
                "trigger": "webhook",
                # local_only e True por padrao no HA. A instancia so e alcancavel
                # pelo Tailscale e o HA trata 100.64/10 como remoto, entao o
                # padrao recusaria todo POST. Aqui o segredo e o id do webhook,
                # nao a topologia da rede.
                "webhook_id": f"rotina_desenho_{slug}",
                "local_only": False,
            }
        ],
        "actions": [
            {
                "action": acao("desenho_bloco"),
                "data": {
                    "pessoa": slug,
                    "doc": "{{ trigger.json.doc | default('') }}",
                    "inicio_ts": "{{ (trigger.json.start | as_timestamp) if trigger.json.start is defined else 0 }}",
                    "fim_ts": "{{ (trigger.json.end | as_timestamp) if trigger.json.end is defined else 0 }}",
                    "segundos": "{{ trigger.json.seconds | default(0) | int(0) }}",
                    "uid": "{{ trigger.json.uid | default('') }}",
                },
            }
        ],
        "mode": "queued",
        "max": 20,
    }


def gerar(
    pessoas: list[dict[str, Any]], acao: Callable[[str], str] = acao_padrao
) -> dict[str, Any]:
    datahora: dict[str, Any] = {}
    automacoes: list[dict[str, Any]] = []
    com_aviso = 0

    for pessoa in pessoas:
        slug, nome = pessoa["slug"], pessoa["nome"]
        datahora.update(_helper(slug, "inicio_dia", nome, "04:00:00"))
        datahora.update(_helper(slug, "hora_banho", nome, "21:00:00"))
        datahora.update(_helper(slug, "desenho_resumo", nome, "23:50:00"))
        automacoes.append(_resumo_desenho(slug, nome))
        automacoes.append(_webhook_desenho(slug, nome, acao))
        notify = pessoa.get("notify")
        if not notify:
            continue
        com_aviso += 1
        automacoes.extend([_agua(slug, nome, notify), _banho(slug, nome, notify),
                           _cabelo(slug, nome, notify), _dente(slug, nome, notify),
                           _banho_aberto(slug, nome, notify),
                           _estudo_aberto(slug, nome, notify)])

    dados: dict[str, Any] = {
        "input_datetime": datahora,
        # Sem `initial`: o valor sobrevive ao restart (restaurado). Sem valor
        # salvo, o template usa 8..22 como padrao. Sempre presentes, para que
        # adicionar o primeiro aparelho depois so precise recarregar automacoes.
        "input_number": {
            "rotina_aviso_inicio": {
                "name": "Rotina - hora de inicio dos avisos",
                "min": 0,
                "max": 23,
                "step": 1,
            },
            "rotina_aviso_fim": {
                "name": "Rotina - hora de fim dos avisos",
                "min": 0,
                "max": 23,
                "step": 1,
            },
        },
    }
    if com_aviso:
        automacoes.append(_tratador(acao))
    if automacoes:
        dados["automation"] = automacoes
    return dados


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
