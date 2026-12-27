import pytest

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.rotina.const import DOMAIN
from custom_components.rotina import services as _svc


async def _cria(hass: HomeAssistant, nome: str = "Teste", areas="livre,rust"):
    if isinstance(areas, str):
        areas = [a.strip() for a in areas.split(",") if a.strip()]
    resultado = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert resultado["type"] == "form"
    resultado = await hass.config_entries.flow.async_configure(
        resultado["flow_id"],
        {"nome": nome, "areas": list(areas)},
    )
    await hass.async_block_till_done()
    assert resultado["type"] == "create_entry"
    return resultado["result"]


async def test_cria_entidades(hass: HomeAssistant):
    await _cria(hass)
    assert float(hass.states.get("number.teste_agua_hoje").state) == 0.0
    assert float(hass.states.get("number.teste_agua_copo").state) == 210.0
    assert hass.states.get("number.teste_estudo_area_rust_semana") is not None
    assert hass.states.get("datetime.teste_ultima_agua") is not None
    assert hass.states.get("text.teste_estudo_area_ativa") is not None
    assert hass.states.get("select.teste_estudo_area").state == "livre"
    assert hass.states.get("sensor.teste_estudo_relatorio") is not None


async def test_servicos_registrados(hass: HomeAssistant):
    await _cria(hass)
    for nome in (
        "agua_registrar",
        "agua_desfazer",
        "dente_escovar",
        "dente_desfazer",
        "banho_iniciar",
        "banho_encerrar",
        "banho_registrar",
        "cabelo_registrar",
        "estudo_registrar",
        "estudo_encerrar",
    ):
        assert hass.services.has_service(DOMAIN, nome), nome


async def test_agua_registrar_e_desfazer(hass: HomeAssistant):
    await _cria(hass)
    await hass.services.async_call(
        DOMAIN, "agua_registrar", {"pessoa": "teste"}, blocking=True
    )
    assert hass.states.get("number.teste_agua_hoje").state == "210.0"
    await hass.services.async_call(
        DOMAIN, "agua_desfazer", {"pessoa": "teste"}, blocking=True
    )
    assert hass.states.get("number.teste_agua_hoje").state == "0.0"


async def test_dente_conta_e_inicia_corrente(hass: HomeAssistant):
    await _cria(hass)
    await hass.services.async_call(
        DOMAIN, "dente_escovar", {"pessoa": "teste"}, blocking=True
    )
    assert hass.states.get("number.teste_dente_hoje").state == "1.0"
    assert hass.states.get("number.teste_corrente_dente").state == "1.0"


async def test_estudo_abre_e_fecha(hass: HomeAssistant):
    await _cria(hass)
    await hass.services.async_call(
        DOMAIN, "estudo_registrar", {"pessoa": "teste", "area": "rust"}, blocking=True
    )
    assert hass.states.get("text.teste_estudo_area_ativa").state == "rust"

    await hass.services.async_call(
        DOMAIN, "estudo_encerrar", {"pessoa": "teste"}, blocking=True
    )
    assert hass.states.get("number.teste_estudo_area_rust_semana").state == "1.0"
    assert hass.states.get("text.teste_estudo_area_ativa").state == ""


async def test_area_invalida_falha(hass: HomeAssistant):
    await _cria(hass, areas="livre")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "estudo_registrar",
            {"pessoa": "teste", "area": "naoexiste"},
            blocking=True,
        )


async def test_pessoa_inexistente_falha(hass: HomeAssistant):
    await _cria(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "agua_registrar", {"pessoa": "naoexiste"}, blocking=True
        )


async def test_options_adiciona_area(hass: HomeAssistant):
    entry = await _cria(hass, areas="livre")
    assert hass.states.get("number.teste_estudo_area_rust_semana") is None

    resultado = await hass.config_entries.options.async_init(entry.entry_id)
    assert resultado["type"] == "form"
    resultado = await hass.config_entries.options.async_configure(
        resultado["flow_id"], {"areas": ["livre", "rust"]}
    )
    await hass.async_block_till_done()

    assert hass.states.get("number.teste_estudo_area_rust_semana") is not None


async def test_remover_entry_remove_entidades(hass: HomeAssistant):
    entry = await _cria(hass)
    assert hass.states.get("number.teste_agua_hoje") is not None
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("number.teste_agua_hoje") is None


async def test_entity_id_vem_do_nome_normalizado(hass: HomeAssistant):
    """So o nome e digitado; o apelido e o entity_id saem dele normalizados."""
    resultado = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    resultado = await hass.config_entries.flow.async_configure(
        resultado["flow_id"],
        {"nome": "Maria Silva", "areas": ["livre"]},
    )
    await hass.async_block_till_done()

    assert resultado["type"] == "create_entry"
    assert resultado["result"].title == "Maria Silva"
    assert resultado["result"].data["slug"] == "maria_silva"
    assert hass.states.get("number.maria_silva_agua_hoje") is not None
    assert hass.states.get("datetime.maria_silva_ultima_agua") is not None
    assert hass.states.get("select.maria_silva_estudo_area") is not None
    assert hass.states.get("number.maria_agua_hoje") is None


async def _tenta(hass: HomeAssistant, nome: str):
    resultado = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(
        resultado["flow_id"], {"nome": nome, "areas": ["livre"]}
    )


async def test_nome_com_acento_e_pontuacao_vira_apelido(hass: HomeAssistant):
    resultado = await _tenta(hass, "Lilián!")
    await hass.async_block_till_done()
    assert resultado["type"] == "create_entry"
    assert resultado["result"].title == "Lilián!"
    assert resultado["result"].data["slug"] == "lilian"
    assert hass.states.get("number.lilian_agua_hoje") is not None


async def test_nome_repetido_aborta_com_aviso(hass: HomeAssistant):
    await _tenta(hass, "Maria")
    await hass.async_block_till_done()
    resultado = await _tenta(hass, "maria")
    assert resultado["type"] == "abort"
    assert resultado["reason"] == "already_configured"


async def test_nome_vazio_recusado(hass: HomeAssistant):
    resultado = await _tenta(hass, "   ")
    assert resultado["type"] == "form"
    assert "nome" in resultado["errors"]


async def test_agua_respeita_piso_e_teto(hass: HomeAssistant):
    """O ml chega cru pela API: nao pode afundar nem estourar o teto da entidade."""
    await _cria(hass)
    await hass.services.async_call(
        DOMAIN, "agua_registrar", {"pessoa": "teste", "ml": 210}, blocking=True
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.teste_agua_hoje", "value": 7500},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN, "agua_registrar", {"pessoa": "teste", "ml": 1000}, blocking=True
    )
    assert hass.states.get("number.teste_agua_hoje").state == "8000.0"

    await hass.services.async_call(
        DOMAIN, "agua_registrar", {"pessoa": "teste", "ml": -500}, blocking=True
    )
    assert hass.states.get("number.teste_agua_hoje").state == "8000.0"


async def test_desenho_registrar_soma_e_e_idempotente(hass: HomeAssistant, monkeypatch):
    """Retry do coletor com o mesmo uid nao pode somar duas vezes.

    O PUT do calendario e substituido por um stub: sem Radicale de verdade o
    bloco e recusado (uid liberado, nada somado) e o teste mediria o ambiente,
    nao a idempotencia.
    """
    await _cria(hass)

    async def _espelhar_falso(*args, **kwargs):
        return None

    monkeypatch.setattr(_svc, "_espelhar", _espelhar_falso)

    async def chama(dados):
        await hass.services.async_call(DOMAIN, "desenho_registrar", dados, blocking=True)

    await chama({"pessoa": "teste", "minutos": 30, "uid": "s1"})
    assert hass.states.get("number.teste_desenho_minutos_hoje").state == "30.0"

    await chama({"pessoa": "teste", "minutos": 30, "uid": "s1"})
    assert hass.states.get("number.teste_desenho_minutos_hoje").state == "30.0"

    await chama({"pessoa": "teste", "minutos": 15, "uid": "s2"})
    assert hass.states.get("number.teste_desenho_minutos_hoje").state == "45.0"
    assert hass.states.get("datetime.teste_desenho_ultima") is not None
