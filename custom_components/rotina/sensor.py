from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .logic import dia_logico
from .services import _areas, _dt, _hora, _num

SENSORES = {
    "agua_hoje": "agua hoje (L)",
    "meta_agua_hoje": "meta de agua hoje (L)",
    "dente_hoje": "escovadas hoje",
    "corrente_dente": "corrente de escovacao",
    "recorde_dente": "recorde de escovacao",
    "folgas_usadas_semana": "folgas usadas na semana",
    "recuperacao_dente": "ultima recuperacao",
    "estudo_total": "estudo acumulado",
    "estudo_semana": "estudo nesta semana",
    "estudo_minutos": "minutos de estudo",
    "estudo_relatorio": "relatorio de estudo",
}

# Dependem de tempo externo (temperatura, input_datetime, virada de dia/semana):
# sem polling, ficam congelados ate o proximo toque. Um tick de seguranca
# a cada 5 min recalcula so estes.
SENSORES_TEMPORAIS = {
    "agua_hoje",
    "corrente_dente",
    "dente_hoje",
    "meta_agua_hoje",
    "estudo_semana",
    "estudo_relatorio",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(RotinaSensor(entry, key) for key in SENSORES)


class RotinaSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        self.chave = key
        self._entry_id = entry.entry_id
        slug = entry.data["slug"]
        self._slug = slug
        self._attr_unique_id = f"{slug}_{key}"
        self.entity_id = f"sensor.{slug}_{key}"
        self._attr_name = key.replace("_", " ")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, slug)},
            name=entry.data["nome"],
            manufacturer="Rotina",
            model="perfil",
        )
        self._attr_native_value = None

    @property
    def _d(self) -> dict:
        return self.hass.data[DOMAIN]["entries"][self._entry_id]

    def _aplicar_meta(self) -> None:
        if self.chave in ("agua_hoje",):
            self._attr_native_unit_of_measurement = "L"
            self._attr_icon = "mdi:cup-water"
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif self.chave == "meta_agua_hoje":
            self._attr_native_unit_of_measurement = "L"
            self._attr_icon = "mdi:cup-water"
        elif self.chave in ("corrente_dente", "recorde_dente", "recuperacao_dente"):
            self._attr_native_unit_of_measurement = "dias"
            self._attr_icon = "mdi:fire"
        elif self.chave == "folgas_usadas_semana":
            self._attr_icon = "mdi:shield-outline"
        elif self.chave == "dente_hoje":
            self._attr_native_unit_of_measurement = "x"
            self._attr_icon = "mdi:toothbrush"
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif self.chave in ("estudo_total", "estudo_semana"):
            self._attr_native_unit_of_measurement = "sessoes"
            self._attr_icon = "mdi:sigma"
            if self.chave == "estudo_total":
                self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif self.chave == "estudo_minutos":
            self._attr_native_unit_of_measurement = "min"
            self._attr_icon = "mdi:timer-outline"
        elif self.chave == "estudo_relatorio":
            self._attr_icon = "mdi:text-box-outline"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._aplicar_meta()
        # sem polling, o primerio valor nunca viria: o sensor nasceria `unknown`
        # e so apareceria no primeiro toque. Calcula uma vez ao entrar.
        self._recalcular()
        self._d.setdefault("sensores", {})[self.chave] = self
        if self.chave in SENSORES_TEMPORAIS:
            self.async_on_remove(
                async_track_time_interval(
                    self.hass, self._tick, timedelta(minutes=5)
                )
            )

    async def async_will_remove_from_hass(self) -> None:
        hass = getattr(self, "hass", None)
        if hass is not None:
            dados = (
                hass.data.get(DOMAIN, {}).get("entries", {}).get(self._entry_id)
            )
            if dados:
                dados.get("sensores", {}).pop(self.chave, None)
        await super().async_will_remove_from_hass()

    async def _tick(self, agora) -> None:
        self.empurrar()

    def empurrar(self) -> None:
        if getattr(self, "hass", None) is None:
            return
        self._recalcular()
        self.async_write_ha_state()

    async def async_update(self) -> None:
        self._recalcular()

    def _recalcular(self) -> None:
        d = self._d
        chave = self.chave
        agora = dt_util.now()

        if chave == "agua_hoje":
            dia, _, _ = self._dia_logico(agora)
            registrado = _dt(d, "agua_dia")
            total = _num(d, "agua_hoje")
            # o contador so zera no primeiro copo; o sensor nao pode mostrar
            # o total de ontem entre a virada e o primeiro toque
            if registrado is not None and dt_util.as_local(registrado).date() != dia:
                total = 0
            self._attr_native_value = round(total / 1000, 2)
        elif chave == "meta_agua_hoje":
            base = _num(d, "meta_agua") or 2000
            estado = self.hass.states.get("sensor.temperatura_maxima_hoje")
            try:
                temperatura = float(estado.state) if estado else -999
            except (TypeError, ValueError):
                temperatura = -999
            extra = 0 if temperatura < -900 or temperatura <= 26 else min((temperatura - 26) * 50, 400)
            self._attr_native_value = round((base + extra) / 1000, 2)
        elif chave == "dente_hoje":
            dia, h, m = self._dia_logico(agora)
            ultima = _dt(d, "ultima_escovada")
            hoje = 0
            if ultima is not None:
                dia_ultima, _ = dia_logico(dt_util.as_local(ultima), h, m)
                if dia_ultima == dia:
                    hoje = int(_num(d, "dente_hoje"))
            self._attr_native_value = hoje
        elif chave == "corrente_dente":
            self._attr_native_value = self._corrente(d)
        elif chave == "recorde_dente":
            self._attr_native_value = int(_num(d, "recorde_dente"))
        elif chave == "folgas_usadas_semana":
            self._attr_native_value = int(_num(d, "folgas_usadas"))
        elif chave == "recuperacao_dente":
            self._attr_native_value = int(_num(d, "ultima_recuperacao"))
        elif chave in ("estudo_total", "estudo_semana", "estudo_minutos"):
            sufixo = {"estudo_total": "total", "estudo_semana": "semana", "estudo_minutos": "minutos"}[chave]
            total = sum(_num(d, f"estudo_area_{a}_{sufixo}") for a in _areas(d))
            # a virada da semana ISO so acontece no proximo estudo; o sensor
            # nao pode exibir a semana passada ate la
            if chave == "estudo_semana" and not self._mesma_semana(_dt(d, "estudo_semana_ref")):
                total = 0
            self._attr_native_value = int(total)
        elif chave == "estudo_relatorio":
            self._attr_native_value = self._relatorio(d)

    def _dia_logico(self, agora):
        h, m = _hora(self.hass, self._slug, "inicio_dia", (4, 0))
        return dia_logico(agora, h, m)[0], h, m

    def _mesma_semana(self, ref) -> bool:
        if ref is None:
            return False
        return dt_util.as_local(ref).strftime("%G-%V") == dt_util.now().strftime("%G-%V")

    def _corrente(self, d: dict) -> int:
        estado = self.hass.states.get(f"input_datetime.{self._slug}_inicio_dia")
        hora, minuto = 4, 0
        if estado and estado.state not in ("unknown", "unavailable", "none", ""):
            try:
                partes = estado.state.split(":")
                hora, minuto = int(partes[0]), int(partes[1])
            except (ValueError, IndexError):
                pass
        agora = dt_util.now()
        corte = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
        hoje = (agora - timedelta(days=1)).date() if agora < corte else agora.date()
        ultimo = _dt(d, "ultima_corrente_dia")
        if ultimo is None:
            return 0
        semana = hoje - timedelta(days=hoje.weekday())
        ref = _dt(d, "semana_ref")
        usadas = 0 if (ref is None or ref.date() != semana) else int(_num(d, "folgas_usadas"))
        lacuna = (hoje - ultimo.date()).days - 1
        return int(_num(d, "corrente_dente")) if lacuna <= (1 - usadas) else 0

    def _relatorio(self, d: dict) -> str:
        areas = _areas(d)
        total = sum(_num(d, f"estudo_area_{a}_total") for a in areas)
        minutos = sum(_num(d, f"estudo_area_{a}_minutos") for a in areas)
        ultima = None
        nome = "-"
        for a in areas:
            if _num(d, f"estudo_area_{a}_total") <= 0:
                continue
            valor = _dt(d, f"estudo_area_{a}_ultima")
            if valor is not None and valor.year > 2000 and (ultima is None or valor > ultima):
                ultima = valor
                nome = a
        if ultima is None:
            return "Ainda sem sessoes. O primeiro toque so precisa acontecer - nao precisa ser bom."
        semana = 0
        if self._mesma_semana(_dt(d, "estudo_semana_ref")):
            semana = int(sum(_num(d, f"estudo_area_{a}_semana") for a in areas))
        plural = "sessao" if total == 1 else "sessoes"
        return (
            f"**{int(total)} {plural}** no acumulado - {int(minutos)} min\n"
            f"Semana: {semana} sessoes\n"
            f"Ultima: {dt_util.as_local(ultima).strftime('%d/%m %H:%M')} ({nome.capitalize()})"
        )
