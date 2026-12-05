from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS
from .services import async_setup_services


async def async_setup(hass: HomeAssistant, config) -> bool:
    hass.data.setdefault(DOMAIN, {"by_slug": {}, "entries": {}})
    await async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    base = hass.data.setdefault(DOMAIN, {"by_slug": {}, "entries": {}})
    base["by_slug"][entry.data["slug"]] = entry.entry_id
    base["entries"][entry.entry_id] = {
        "entry": entry,
        "entities": {},
        "areas": list(entry.options.get("areas", entry.data["areas"])),
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    desmontou = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if desmontou:
        base = hass.data.get(DOMAIN, {})
        base.get("by_slug", {}).pop(entry.data["slug"], None)
        base.get("entries", {}).pop(entry.entry_id, None)
    return desmontou
