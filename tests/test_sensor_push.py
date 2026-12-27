"""Sensores derivados recebem push quando uma entidade de base muda."""

from datetime import datetime, timezone
from types import SimpleNamespace

from homeassistant import config_entries
from homeassistant.core import HomeAssistant

from custom_components.rotina.const import DOMAIN
from custom_components.rotina.sensor import RotinaSensor
from custom_components.rotina.services import _set_dt, _set_num


async def _cria(hass: HomeAssistant, nome: str = "Teste", areas="livre,rust"):
    if isinstance(areas, str):
        areas = [a.strip() for a in areas.split(",") if a.strip()]
    resultado = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    resultado = await hass.config_entries.flow.async_configure(
        resultado["flow_id"],
        {"nome": nome, "areas": list(areas)},
    )
    await hass.async_block_till_done()
    assert resultado["type"] == "create_entry"
    return resultado["result"]


def test_sensor_nao_faz_polling():
    # O metaclass do HA transforma todo `_attr_*` em property
    # (helpers/entity.py: `property(fget=attrgetter("__attr_<nome>"))`), entao
    # olhar a classe devolve uma property. A checagem honesta e na instancia,
    # pela API publica.
    entry = SimpleNamespace(entry_id="e1", data={"slug": "teste", "nome": "Teste"})
    sensor = RotinaSensor(entry, "agua_hoje")
    assert sensor.should_poll is False


async def test_sensor_registra_em_sensores(hass: HomeAssistant):
    entry = await _cria(hass)
    d = hass.data[DOMAIN]["entries"][entry.entry_id]
    assert "sensores" in d
    assert isinstance(d["sensores"].get("agua_hoje"), RotinaSensor)


async def test_setter_de_number_atualiza_sensor_no_mesmo_ciclo(hass: HomeAssistant):
    entry = await _cria(hass)
    d = hass.data[DOMAIN]["entries"][entry.entry_id]
    sensor = d["sensores"]["agua_hoje"]

    await _set_num(d, "agua_hoje", 420)

    assert sensor.native_value == 0.42
    assert hass.states.get("sensor.teste_agua_hoje").state == "0.42"


async def test_setter_de_datetime_atualiza_sensor_corrente(hass: HomeAssistant):
    entry = await _cria(hass)
    d = hass.data[DOMAIN]["entries"][entry.entry_id]
    await _set_num(d, "corrente_dente", 3)

    await _set_dt(d, "ultima_corrente_dia", datetime.now(timezone.utc))

    assert d["sensores"]["corrente_dente"].native_value == 3


def test_empurrar_sem_hass_nao_levanta():
    entry = SimpleNamespace(
        entry_id="e1", data={"slug": "teste", "nome": "Teste"}
    )
    sensor = RotinaSensor(entry, "agua_hoje")
    sensor.empurrar()


async def test_sensor_tem_valor_inicial(hass: HomeAssistant):
    """Sem polling, o sensor precisa calcular uma vez ao entrar.

    Sem isso o estado nasce `unknown` e so aparece no primeiro toque.
    """
    await _cria(hass)
    estado = hass.states.get("sensor.teste_agua_hoje").state
    assert estado not in ("unknown", "unavailable")
    assert float(estado) == 0.0
