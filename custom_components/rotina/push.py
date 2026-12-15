"""Avisa os sensores derivados que uma entidade de base mudou."""
from homeassistant.core import HomeAssistant


def empurrar_sensores(hass: HomeAssistant, entrada: dict) -> None:
    for sensor in list((entrada or {}).get("sensores", {}).values()):
        sensor.empurrar()
