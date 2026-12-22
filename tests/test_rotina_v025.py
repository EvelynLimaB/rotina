from pathlib import Path
from types import SimpleNamespace

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.rotina import packages_config
from custom_components.rotina.config_flow import _notificacoes
from custom_components.rotina.const import DOMAIN, NOTIFY_DESLIGADO


class _Cfg:
    def __init__(self, d):
        self._d = d

    def path(self, *partes):
        return str(Path(self._d, *partes))


def _hass_fake(tmp_path):
    return SimpleNamespace(config=_Cfg(tmp_path))


def test_inserir_packages_sem_bloco_homeassistant():
    texto = "default_config:\n\nautomation: !include automations.yaml\n"
    novo = packages_config.inserir_packages(texto)
    assert novo is not None
    assert novo.endswith("homeassistant:\n  packages: !include_dir_named packages\n")
    assert "default_config:" in novo


def test_inserir_packages_no_bloco_existente_respeita_indentacao():
    texto = "homeassistant:\n    name: Casa\n    time_zone: America/Sao_Paulo\n"
    novo = packages_config.inserir_packages(texto)
    assert novo is not None
    linhas = novo.splitlines()
    assert linhas[0] == "homeassistant:"
    assert linhas[1] == "    packages: !include_dir_named packages"
    assert linhas[2] == "    name: Casa"


def test_inserir_packages_ja_presente_devolve_none():
    texto = "homeassistant:\n  packages: !include_dir_named packages\n  name: Casa\n"
    assert packages_config.inserir_packages(texto) is None


def test_inserir_packages_homeassistant_inline_devolve_none():
    texto = "homeassistant: !include home.yaml\n"
    assert packages_config.inserir_packages(texto) is None


def test_garantir_edita_config_com_backup_e_valida(tmp_path):
    (tmp_path / "configuration.yaml").write_text("default_config:\n", encoding="utf-8")
    (tmp_path / "packages").mkdir()
    hass = _hass_fake(tmp_path)
    estado, backup = packages_config.garantir(hass)
    assert estado == "editado"
    assert backup
    assert (
        tmp_path / "backups" / backup / "configuration.yaml"
    ).read_text(encoding="utf-8") == "default_config:\n"
    assert "packages: !include_dir_named packages" in (
        tmp_path / "configuration.yaml"
    ).read_text(encoding="utf-8")
    assert packages_config.garantir(hass) == ("ok", "")


def test_garantir_sem_configuration_yaml_nao_cria_nada(tmp_path):
    hass = _hass_fake(tmp_path)
    assert packages_config.garantir(hass) == ("falhou", "")
    assert not (tmp_path / "configuration.yaml").exists()


def test_garantir_homeassistant_inline_falha_sem_alterar(tmp_path):
    original = "homeassistant: !include home.yaml\n"
    (tmp_path / "configuration.yaml").write_text(original, encoding="utf-8")
    hass = _hass_fake(tmp_path)
    assert packages_config.garantir(hass) == ("falhou", "")
    assert (tmp_path / "configuration.yaml").read_text(encoding="utf-8") == original


def test_notificacoes_oferece_desligado_e_rotulo_amigavel(hass: HomeAssistant):
    async def _fake(call):
        return None

    hass.services.async_register("notify", "mobile_app_maria_cel", _fake)
    hass.services.async_register("notify", "persistent_notification", _fake)
    opcoes = _notificacoes(hass)
    assert opcoes[NOTIFY_DESLIGADO] == "Desligado (sem lembretes)"
    assert opcoes["mobile_app_maria_cel"] == "App Home Assistant: maria_cel"
    assert "persistent_notification" not in opcoes


async def test_fluxo_salva_desligado_e_nao_gera_automacao(hass: HomeAssistant):
    from custom_components.rotina import _notify_da_pessoa

    resultado = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert resultado["type"] == "form"
    resultado = await hass.config_entries.flow.async_configure(
        resultado["flow_id"],
        {
            "slug": "maria",
            "nome": "Maria",
            "areas": "livre",
            "notify": NOTIFY_DESLIGADO,
        },
    )
    await hass.async_block_till_done()
    assert resultado["type"] == "create_entry"
    entry = resultado["result"]
    assert await _notify_da_pessoa(hass, entry) == (None, True)
    pacote = Path(hass.config.path("packages/rotina.yaml")).read_text(encoding="utf-8")
    assert "notify.-" not in pacote
    assert "maria_inicio_dia" in pacote


async def test_options_salva_desligado(hass: HomeAssistant):
    from custom_components.rotina import _notify_da_pessoa

    resultado = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    resultado = await hass.config_entries.flow.async_configure(
        resultado["flow_id"],
        {"slug": "maria", "nome": "Maria", "areas": "livre"},
    )
    await hass.async_block_till_done()
    entry = resultado["result"]

    resultado = await hass.config_entries.options.async_init(entry.entry_id)
    assert resultado["type"] == "form"
    resultado = await hass.config_entries.options.async_configure(
        resultado["flow_id"],
        {"areas": "livre", "notify": NOTIFY_DESLIGADO},
    )
    await hass.async_block_till_done()
    assert entry.options.get("notify") == NOTIFY_DESLIGADO
    assert await _notify_da_pessoa(hass, entry) == (None, True)


async def test_avisa_reinicio_agenda_restart(hass: HomeAssistant):
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import (
        async_fire_time_changed,
        async_mock_service,
    )

    from custom_components.rotina import _avisa_reinicio

    chamadas = async_mock_service(hass, "homeassistant", "restart")
    _avisa_reinicio(hass, "backup-teste")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    assert len(chamadas) == 1


async def test_reparo_sem_notificacao_cria_e_remove(hass: HomeAssistant):
    from custom_components.rotina import _avisa_notificacao

    _avisa_notificacao(hass, [{"nome": "Maria", "notify_ok": False}])
    registro = ir.async_get(hass)
    issue = registro.async_get_issue(DOMAIN, "sem_notificacao")
    assert issue is not None
    assert issue.translation_placeholders == {"pessoas": "Maria"}

    _avisa_notificacao(hass, [{"nome": "Maria", "notify_ok": True}])
    assert registro.async_get_issue(DOMAIN, "sem_notificacao") is None
