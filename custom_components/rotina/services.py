from __future__ import annotations

import base64
import urllib.request
import uuid
from datetime import datetime, time, timedelta, timezone

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NUMBERS
from .logic import (
    areas_de_chaves,
    decidir_corrente,
    dia_logico,
    minutos_entre,
    minutos_sessao,
    novo_agua,
)

BASE_SCHEMA = vol.Schema({vol.Required("pessoa"): str})
ML_SCHEMA = BASE_SCHEMA.extend({vol.Optional("ml"): vol.Coerce(int)})
AREA_SCHEMA = BASE_SCHEMA.extend({vol.Optional("area"): str})
DESENHO_SCHEMA = BASE_SCHEMA.extend(
    {
        vol.Optional("minutos"): vol.Coerce(int),
        vol.Optional("inicio_ts"): vol.Coerce(float),
        vol.Optional("fim_ts"): vol.Coerce(float),
        vol.Optional("uid"): str,
    }
)


# ---------------------------------------------------------------- acesso

def _dados(hass: HomeAssistant, slug: str) -> dict:
    base = hass.data.get(DOMAIN, {})
    entry_id = base.get("by_slug", {}).get(slug)
    if not entry_id:
        raise ServiceValidationError(f"Perfil '{slug}' nao existe")
    return base["entries"][entry_id]


def _num(d: dict, key: str) -> float:
    ent = d["entities"].get(key)
    return float(ent.native_value or 0) if ent else 0.0


async def _set_num(d: dict, key: str, valor: float) -> None:
    ent = d["entities"].get(key)
    if ent:
        await ent.async_set_native_value(float(valor))


def _dt(d: dict, key: str):
    ent = d["entities"].get(key)
    return ent.native_value if ent else None


async def _set_dt(d: dict, key: str, valor) -> None:
    ent = d["entities"].get(key)
    if ent:
        await ent.async_set_value(valor)


def _txt(d: dict, key: str) -> str:
    ent = d["entities"].get(key)
    return ent.native_value or "" if ent else ""


async def _set_txt(d: dict, key: str, valor: str) -> None:
    ent = d["entities"].get(key)
    if ent:
        await ent.async_set_value(valor)


def _hora(hass: HomeAssistant, slug: str, key: str, padrao: tuple[int, int]) -> tuple[int, int]:
    estado = hass.states.get(f"input_datetime.{slug}_{key}")
    if estado and estado.state not in ("unknown", "unavailable", "none", ""):
        partes = estado.state.split(":")
        try:
            return int(partes[0]), int(partes[1])
        except (ValueError, IndexError):
            pass
    return padrao


def _dia_logico(agora: datetime, corte_hora: int, corte_min: int):
    return dia_logico(agora, corte_hora, corte_min)


# ---------------------------------------------------------------- calendario

def _config_radicale() -> dict:
    conf = {
        "base": "http://100.81.206.22:5232",
        "user": "eve",
        "passfile": "/config/.radicale_pass",
    }
    try:
        with open("/config/radicale.conf", "r", encoding="utf-8") as f:
            for linha in f:
                linha = linha.strip()
                if linha and not linha.startswith("#") and "=" in linha:
                    k, v = linha.split("=", 1)
                    conf[k.strip()] = v.strip()
    except FileNotFoundError:
        pass
    return conf


def _put_evento(slug: str, resumo: str, dur: int, uid: str | None, inicio_ts, fim_ts) -> str:
    conf = _config_radicale()
    with open(conf["passfile"], "r", encoding="utf-8") as f:
        senha = f.read().strip()

    if inicio_ts and fim_ts:
        inicio = datetime.fromtimestamp(float(inicio_ts), timezone.utc)
        fim = datetime.fromtimestamp(float(fim_ts), timezone.utc)
    else:
        fim = datetime.now(timezone.utc)
        inicio = fim - timedelta(minutes=dur)

    inicio = inicio.replace(microsecond=0)
    fim = fim.replace(microsecond=0)
    uid = uid or "rotina-%s-%s@%s" % (fim.strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:6], slug)

    fmt = "%Y%m%dT%H%M%SZ"
    corpo = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Rotina//PT-BR",
            "BEGIN:VEVENT",
            "UID:" + uid,
            "DTSTAMP:" + fim.strftime(fmt),
            "DTSTART:" + inicio.strftime(fmt),
            "DTEND:" + fim.strftime(fmt),
            "SUMMARY:" + resumo,
            "X-ROTINA-ALVO:" + slug,
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    ).encode("utf-8")

    token = base64.b64encode((conf["user"] + ":" + senha).encode()).decode()
    url = "%s/%s/realizado/%s.ics" % (conf["base"].rstrip("/"), slug, uid)
    req = urllib.request.Request(
        url,
        data=corpo,
        method="PUT",
        headers={
            "Authorization": "Basic " + token,
            "Content-Type": "text/calendar; charset=utf-8",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return "HTTP %s" % r.status


async def _espelhar(hass, slug, resumo, dur, uid=None, inicio_ts=None, fim_ts=None):
    """Grava o evento em segundo plano.

    Aguardar aqui colocava o calendario no caminho do toque: com o Radicale
    travado, a acao ficava 15 s (timeout do urllib) esperando. O estado da
    rotina ja foi escrito antes; o evento e derivado e pode atrasar.
    """

    async def _tarefa():
        try:
            await hass.async_add_executor_job(
                _put_evento, slug, resumo, dur, uid, inicio_ts, fim_ts
            )
        except Exception:  # noqa: BLE001
            # Falha de calendario nunca derruba a rotina.
            pass

    hass.async_create_task(_tarefa())


# ---------------------------------------------------------------- agua

async def _agua_registrar(hass: HomeAssistant, call: ServiceCall) -> None:
    d = _dados(hass, call.data["pessoa"])
    copo = call.data.get("ml") or _num(d, "agua_copo") or 210
    try:
        copo = float(copo)
    except (TypeError, ValueError):
        raise ServiceValidationError("ml precisa ser um numero") from None
    # selector do services.yaml e dica de UI: o que chega pela API e cru
    copo = max(0.0, min(copo, float(NUMBERS["agua_copo"]["max"])))
    agora = dt_util.now()
    h, m = _hora(hass, call.data["pessoa"], "inicio_dia", (4, 0))
    dia, _ = _dia_logico(agora, h, m)

    anterior = _dt(d, "agua_dia")
    atual = _num(d, "agua_hoje")
    novo = novo_agua(copo, atual, anterior.date() if anterior else None, dia)
    novo = max(0.0, min(novo, float(NUMBERS["agua_hoje"]["max"])))

    await _set_num(d, "agua_hoje", novo)
    await _set_dt(d, "agua_dia", datetime.combine(dia, time.min, tzinfo=agora.tzinfo))
    await _set_dt(d, "ultima_agua", agora)


async def _agua_desfazer(hass: HomeAssistant, call: ServiceCall) -> None:
    d = _dados(hass, call.data["pessoa"])
    copo = _num(d, "agua_copo") or 210
    novo = max(_num(d, "agua_hoje") - copo, 0)
    await _set_num(d, "agua_hoje", novo)


# ---------------------------------------------------------------- dente

async def _dente_escovar(hass: HomeAssistant, call: ServiceCall) -> None:
    d = _dados(hass, call.data["pessoa"])
    agora = dt_util.now()
    h, m = _hora(hass, call.data["pessoa"], "inicio_dia", (4, 0))
    dia, corte = _dia_logico(agora, h, m)

    ultima = _dt(d, "ultima_escovada")
    base = 0 if (ultima is None or ultima < corte) else _num(d, "dente_hoje")
    novo = min(base + 1, 10)

    await _set_num(d, "dente_hoje", novo)
    await _set_dt(d, "ultima_escovada", agora)

    # corrente com folga semanal
    semana = dia - timedelta(days=dia.weekday())
    ref = _dt(d, "semana_ref")
    usadas = 0.0 if (ref is None or ref.date() != semana) else _num(d, "folgas_usadas")

    if ref is None or ref.date() != semana:
        await _set_num(d, "folgas_usadas", 0)
        await _set_dt(d, "semana_ref", datetime.combine(semana, time.min, tzinfo=agora.tzinfo))

    ultimo_dia = _dt(d, "ultima_corrente_dia")
    corrente = _num(d, "corrente_dente")
    recorde = _num(d, "recorde_dente")

    if ultimo_dia is None or corrente == 0:
        await _set_num(d, "corrente_dente", 1)
        await _set_dt(d, "ultima_corrente_dia", datetime.combine(dia, time.min, tzinfo=agora.tzinfo))
        await _set_num(d, "recorde_dente", max(recorde, 1))
        return

    if ultimo_dia.date() == dia:
        return

    lacuna = (dia - ultimo_dia.date()).days - 1
    nova_corrente, nova_folgas, novo_recorde, quebrou = decidir_corrente(
        int(corrente), int(recorde), int(usadas), lacuna
    )

    if quebrou:
        await _set_num(d, "ultima_recuperacao", lacuna)

    await _set_num(d, "folgas_usadas", nova_folgas)
    await _set_num(d, "corrente_dente", nova_corrente)
    await _set_dt(d, "ultima_corrente_dia", datetime.combine(dia, time.min, tzinfo=agora.tzinfo))
    await _set_num(d, "recorde_dente", novo_recorde)


async def _dente_desfazer(hass: HomeAssistant, call: ServiceCall) -> None:
    d = _dados(hass, call.data["pessoa"])
    await _set_num(d, "dente_hoje", max(_num(d, "dente_hoje") - 1, 0))


# ---------------------------------------------------------------- banho

async def _banho_iniciar(hass: HomeAssistant, call: ServiceCall) -> None:
    d = _dados(hass, call.data["pessoa"])
    await _set_dt(d, "banho_inicio", dt_util.now())


async def _banho_registrar(hass: HomeAssistant, call: ServiceCall) -> None:
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    await _set_dt(d, "ultimo_banho", dt_util.now())
    dur = int(_num(d, "duracao_banho") or 25)
    await _espelhar(hass, slug, "Banho", dur)


async def _banho_encerrar(hass: HomeAssistant, call: ServiceCall) -> None:
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    inicio = _dt(d, "banho_inicio")
    if inicio is None:
        return

    agora = dt_util.now()
    minutos = max(minutos_entre(inicio, agora), 1)

    if minutos > 180:
        await _set_dt(d, "banho_inicio", datetime(1970, 1, 1, tzinfo=timezone.utc))
        await _banho_registrar(hass, call)
        return

    cabelo = _dt(d, "ultimo_cabelo")
    lavou = cabelo is not None and cabelo >= inicio
    resumo = "Banho + cabelo" if lavou else "Banho"
    uid = "rotina-banho-%s@%s" % (agora.strftime("%Y%m%d%H%M%S"), slug)

    await _set_dt(d, "ultimo_banho", agora)
    await _set_dt(d, "banho_inicio", datetime(1970, 1, 1, tzinfo=timezone.utc))
    await _set_num(d, "duracao_banho", minutos)
    await _espelhar(
        hass, slug, resumo, minutos, uid, inicio.timestamp(), agora.timestamp()
    )
    await _set_txt(d, "ultimo_evento_banho", uid)


async def _cabelo_registrar(hass: HomeAssistant, call: ServiceCall) -> None:
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    agora = dt_util.now()
    await _set_dt(d, "ultimo_cabelo", agora)

    uid = _txt(d, "ultimo_evento_banho")
    fim = _dt(d, "ultimo_banho")
    dur = int(_num(d, "duracao_banho") or 0)
    if not uid or fim is None or (agora - fim).total_seconds() > 3600:
        return

    await _espelhar(
        hass,
        slug,
        "Banho + cabelo",
        dur,
        uid,
        fim.timestamp() - dur * 60,
        fim.timestamp(),
    )


# ---------------------------------------------------------------- estudo

def _areas(d: dict) -> list[str]:
    return areas_de_chaves(d["entities"].keys())


async def _estudo_registrar(hass: HomeAssistant, call: ServiceCall) -> None:
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    agora = dt_util.now()

    if _txt(d, "estudo_area_ativa"):
        await _estudo_encerrar(hass, call)

    # rollover da semana ISO
    semana_atual = agora.strftime("%G-%V")
    ref = _dt(d, "estudo_semana_ref")
    ref_semana = ref.strftime("%G-%V") if ref else "nenhuma"

    if ref_semana != semana_atual:
        for area in _areas(d):
            await _set_num(d, f"estudo_area_{area}_anterior", _num(d, f"estudo_area_{area}_semana"))
            await _set_num(d, f"estudo_area_{area}_semana", 0)
        await _set_num(d, "estudo_minutos_semana", 0)
        await _set_dt(d, "estudo_semana_ref", agora)

    area = call.data.get("area") or _txt(d, "area_escolhida")
    if not area:
        ent = d["entities"].get("estudo_area_select")
        area = getattr(ent, "current_option", None) if ent else None
    if not area or f"estudo_area_{area}_semana" not in d["entities"]:
        raise ServiceValidationError(f"Area '{area}' nao existe no perfil '{slug}'")

    await _set_num(d, f"estudo_area_{area}_semana", _num(d, f"estudo_area_{area}_semana") + 1)
    await _set_num(d, f"estudo_area_{area}_total", _num(d, f"estudo_area_{area}_total") + 1)
    await _set_dt(d, f"estudo_area_{area}_ultima", agora)
    await _set_txt(d, "estudo_area_ativa", area)
    await _set_dt(d, "estudo_inicio", agora)


async def _estudo_encerrar(hass: HomeAssistant, call: ServiceCall) -> None:
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    ativa = _txt(d, "estudo_area_ativa")
    inicio = _dt(d, "estudo_inicio")

    if not ativa or inicio is None:
        return

    minutos = minutos_sessao(inicio, dt_util.now())

    if minutos > 0:
        await _set_num(d, f"estudo_area_{ativa}_minutos", _num(d, f"estudo_area_{ativa}_minutos") + minutos)
        await _set_num(d, "estudo_minutos_semana", _num(d, "estudo_minutos_semana") + minutos)

    await _set_txt(d, "estudo_area_ativa", "")

    if minutos > 0:
        await _espelhar(hass, slug, f"Estudo - {ativa}", minutos)


# ---------------------------------------------------------------- desenho

async def _soma_desenho(hass: HomeAssistant, slug: str, d: dict, minutos: int) -> None:
    agora = dt_util.now()
    h, m = _hora(hass, slug, "inicio_dia", (4, 0))
    dia, _ = _dia_logico(agora, h, m)
    anterior = _dt(d, "desenho_dia")
    base = 0.0 if (anterior is None or anterior.date() != dia) else _num(d, "desenho_minutos_hoje")
    await _set_num(d, "desenho_minutos_hoje", max(0.0, min(base + minutos, 1440.0)))
    await _set_dt(d, "desenho_dia", datetime.combine(dia, time.min, tzinfo=agora.tzinfo))
    await _set_dt(d, "desenho_ultima", agora)


async def _desenho_iniciar(hass: HomeAssistant, call: ServiceCall) -> None:
    d = _dados(hass, call.data["pessoa"])
    await _set_dt(d, "desenho_inicio", dt_util.now())


async def _desenho_encerrar(hass: HomeAssistant, call: ServiceCall) -> None:
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    inicio = _dt(d, "desenho_inicio")
    if inicio is None:
        return

    agora = dt_util.now()
    minutos = minutos_sessao(inicio, agora)
    await _set_dt(d, "desenho_inicio", datetime(1970, 1, 1, tzinfo=timezone.utc))
    if minutos <= 0:
        return

    await _soma_desenho(hass, slug, d, minutos)
    uid = "rotina-desenho-%s@%s" % (agora.strftime("%Y%m%d%H%M%S"), slug)
    await _espelhar(
        hass, slug, "Desenho", minutos, uid, inicio.timestamp(), agora.timestamp()
    )


async def _desenho_registrar(hass: HomeAssistant, call: ServiceCall) -> None:
    """Entrada automatica (coletor do app). `uid` torna a chamada idempotente."""
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    minutos = int(call.data.get("minutos") or 0)
    if minutos <= 0:
        return

    inicio_ts = call.data.get("inicio_ts")
    fim_ts = call.data.get("fim_ts")
    uid = call.data.get("uid")
    if not uid or not inicio_ts or not fim_ts:
        fim = dt_util.now()
        uid = uid or "rotina-desenho-%s@%s" % (fim.strftime("%Y%m%d%H%M%S"), slug)
        fim_ts = fim.timestamp()
        inicio_ts = fim_ts - minutos * 60

    # idempotencia: o mesmo uid nao soma duas vezes (retry do coletor)
    aplicados = [u for u in _txt(d, "desenho_uids").split(",") if u]
    if uid in aplicados:
        return
    await _set_txt(d, "desenho_uids", ",".join((aplicados + [uid])[-20:]))

    await _soma_desenho(hass, slug, d, minutos)
    await _espelhar(hass, slug, "Desenho", minutos, uid, inicio_ts, fim_ts)


async def _desenho_resumo(hass: HomeAssistant, call: ServiceCall) -> None:
    """Evento de resumo do dia, para a agenda. Nao conta como sessao."""
    slug = call.data["pessoa"]
    d = _dados(hass, slug)
    agora = dt_util.now()
    h, m = _hora(hass, slug, "inicio_dia", (4, 0))
    dia, _ = _dia_logico(agora, h, m)
    anterior = _dt(d, "desenho_dia")
    minutos = 0 if (anterior is None or anterior.date() != dia) else int(_num(d, "desenho_minutos_hoje"))
    if minutos <= 0:
        return

    uid = "rotina-desenho-resumo-%s@%s" % (dia.isoformat(), slug)
    resumo = "Resumo: desenho — %d h %02d" % (minutos // 60, minutos % 60)
    await _espelhar(hass, slug, resumo, 0, uid, agora.timestamp(), agora.timestamp())


# ---------------------------------------------------------------- registro

async def async_setup_services(hass: HomeAssistant) -> None:
    servicos = {
        "agua_registrar": (_agua_registrar, ML_SCHEMA),
        "agua_desfazer": (_agua_desfazer, BASE_SCHEMA),
        "dente_escovar": (_dente_escovar, BASE_SCHEMA),
        "dente_desfazer": (_dente_desfazer, BASE_SCHEMA),
        "banho_iniciar": (_banho_iniciar, BASE_SCHEMA),
        "banho_encerrar": (_banho_encerrar, BASE_SCHEMA),
        "banho_registrar": (_banho_registrar, BASE_SCHEMA),
        "cabelo_registrar": (_cabelo_registrar, BASE_SCHEMA),
        "estudo_registrar": (_estudo_registrar, AREA_SCHEMA),
        "estudo_encerrar": (_estudo_encerrar, BASE_SCHEMA),
        "desenho_iniciar": (_desenho_iniciar, BASE_SCHEMA),
        "desenho_encerrar": (_desenho_encerrar, BASE_SCHEMA),
        "desenho_registrar": (_desenho_registrar, DESENHO_SCHEMA),
        "desenho_resumo": (_desenho_resumo, BASE_SCHEMA),
    }
    def _adaptar(handler):
        async def chamada(call: ServiceCall) -> None:
            await handler(hass, call)

        return chamada

    for nome, (handler, schema) in servicos.items():
        hass.services.async_register(DOMAIN, nome, _adaptar(handler), schema=schema)
