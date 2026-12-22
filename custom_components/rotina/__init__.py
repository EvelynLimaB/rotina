from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EVENT_SERVICE_REGISTERED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, PLATFORMS
from .dashboard import ARQUIVO, SCRIPT_DA_CASA, aplicar, texto
from . import pacote
from .pacote import ARQUIVO as PACOTE
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config) -> bool:
    hass.data.setdefault(DOMAIN, {"by_slug": {}, "entries": {}})
    await async_setup_services(hass)

    async def _regera(event=None) -> None:
        """No boot e quando um notify mobile_app aparece, refaz pacote/automacoes.

        A entry pode ser carregada antes do mobile_app registrar
        notify.mobile_app_*, entao a resolucao automatica de aparelho so ve o
        servico depois; sem isso a pessoa ficaria sem lembretes ate um restart.
        """
        mudou = await _atualiza_dashboard(hass)
        if mudou and hass.services.has_service("automation", "reload"):
            try:
                await hass.services.async_call("automation", "reload", blocking=False)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("rotina: falha ao recarregar automacoes", exc_info=True)

    @callback
    def _agenda_regera(_event=None) -> None:
        """Agenda _regera no loop do HA (o evento pode vir de outra thread)."""
        hass.loop.call_soon_threadsafe(hass.async_create_task, _regera())

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _agenda_regera)

    @callback
    def _servico_registrado(event) -> None:
        if event.data.get("domain") != "notify":
            return
        if not str(event.data.get("service", "")).startswith("mobile_app_"):
            return
        _agenda_regera()

    hass.bus.async_listen(EVENT_SERVICE_REGISTERED, _servico_registrado)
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
    entry.async_on_unload(entry.add_update_listener(_reconfigura))
    await _atualiza_dashboard(hass)
    return True


def _resolvedor_de_acao(hass: HomeAssistant):
    """Botao chama `script.<nome>` se a casa tem o script; senao `rotina.<nome>`."""

    def acao(nome: str) -> str:
        alvo = SCRIPT_DA_CASA.get(nome, nome)
        if "script" in hass.config.components and hass.services.has_service(
            "script", alvo
        ):
            return f"script.{alvo}"
        return f"rotina.{nome}"

    return acao


async def _usuario_da_pessoa(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """Id do usuario do HA que ve este bloco.

    Escolha explicita (options ou data) vence. Sem escolha, casa pelo nome —
    e o caso das entries criadas antes de existir a opcao.
    """
    usuarios = await hass.auth.async_get_users()

    for origem in (entry.options, entry.data):
        escolhido = origem.get("user_id") or None
        if escolhido:
            if any(u.id == escolhido for u in usuarios):
                return escolhido
            _LOGGER.warning(
                "rotina: user_id %s de %s nao existe mais; bloco sem visibilidade",
                escolhido,
                entry.data["slug"],
            )
            return None

    alvo = entry.data["nome"].strip().casefold()
    for usuario in usuarios:
        if usuario.name and usuario.name.strip().casefold() == alvo:
            return usuario.id

    _LOGGER.info(
        "rotina: nenhum usuario do HA chamado '%s'; bloco visivel para todos",
        entry.data["nome"],
    )
    return None


async def _notify_da_pessoa(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """Servico notify do aparelho da pessoa.

    Escolha explicita (options ou data) vence. Sem escolha, casa pelo slug:
    mobile_app_<slug> ou mobile_app_<slug>_* (unico candidato). Assim quem foi
    criado antes de o celular registrar no app ganha lembretes sozinho.
    """
    for origem in (entry.options, entry.data):
        escolhido = origem.get("notify")
        if escolhido:
            # Nao consulta hass.services aqui: no boot a entry pode carregar
            # antes do mobile_app registrar notify.mobile_app_*.
            return escolhido

    slug = entry.data["slug"]
    servicos = hass.services.async_services().get("notify", {})
    candidatos = sorted(
        nome
        for nome in servicos
        if nome == f"mobile_app_{slug}" or nome.startswith(f"mobile_app_{slug}_")
    )
    if len(candidatos) == 1:
        _LOGGER.info(
            "rotina: %s usa notify.%s automaticamente (unico mobile_app do slug)",
            slug,
            candidatos[0],
        )
        return candidatos[0]
    if len(candidatos) > 1:
        _LOGGER.warning(
            "rotina: %s tem varios notify mobile_app_%s_* (%s); escolha o aparelho nas opcoes",
            slug,
            slug,
            ", ".join(candidatos),
        )
    return None


URL_DASHBOARD = "rotina"
TITULO_DASHBOARD = "Rotina"
ICONE = "mdi:water-outline"


def _registra_painel(hass: HomeAssistant) -> None:
    """Registra o dashboard na barra lateral sem bloco `lovelace:` no YAML.

    `frontend.async_register_built_in_panel` e publico; `LovelaceYAML` e interno
    do componente lovelace. Por isso o try: se a API mudar, o dashboard continua
    sendo escrito e o INSTALAR explica o bloco manual.
    """
    try:
        from homeassistant.components import frontend
        from homeassistant.components.lovelace import LOVELACE_DATA
        from homeassistant.components.lovelace.dashboard import LovelaceYAML

        dados = hass.data.get(LOVELACE_DATA)
        if dados is None or URL_DASHBOARD in dados.dashboards:
            return
        configuracao = {
            "mode": "yaml",
            "title": TITULO_DASHBOARD,
            "icon": ICONE,
            "show_in_sidebar": True,
            "require_admin": False,
            "filename": ARQUIVO,
        }
        dados.dashboards[URL_DASHBOARD] = LovelaceYAML(
            hass, URL_DASHBOARD, configuracao
        )
        frontend.async_register_built_in_panel(
            hass,
            "lovelace",
            frontend_url_path=URL_DASHBOARD,
            require_admin=False,
            show_in_sidebar=True,
            sidebar_title=TITULO_DASHBOARD,
            sidebar_icon=ICONE,
            config={"mode": "yaml"},
            update=False,
        )
        _LOGGER.info("rotina: dashboard '%s' registrado", URL_DASHBOARD)
    except Exception:  # noqa: BLE001 - fallback e o bloco lovelace manual
        _LOGGER.warning(
            "rotina: nao consegui registrar o dashboard automaticamente; "
            "use o bloco `lovelace:` do INSTALAR",
            exc_info=True,
        )


def _escreve(hass: HomeAssistant, pessoas: list[dict]) -> tuple[str, str]:
    quadro = [
        {k: p[k] for k in ("slug", "nome", "areas", "user_id", "hora_banho")}
        for p in pessoas
    ]
    return (
        aplicar(
            hass.config.path(ARQUIVO),
            texto(quadro, _resolvedor_de_acao(hass)),
        ),
        aplicar(hass.config.path(PACOTE), pacote.texto(pessoas, _resolvedor_de_acao(hass))),
    )


async def _atualiza_dashboard(
    hass: HomeAssistant, excluir: str | None = None
) -> None:
    """Regera dashboard e pacote a partir das entries. Nunca derruba o setup."""
    try:
        pessoas = []
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.entry_id == excluir:
                continue
            slug = entry.data["slug"]
            pessoas.append(
                {
                    "slug": slug,
                    "nome": entry.data["nome"],
                    "areas": list(entry.options.get("areas", entry.data["areas"])),
                    "user_id": await _usuario_da_pessoa(hass, entry),
                    "hora_banho": hass.states.get(
                        f"input_datetime.{slug}_hora_banho"
                    )
                    is not None,
                    "notify": await _notify_da_pessoa(hass, entry),
                }
            )
        if not pessoas:
            return False
        resultado, pacote_resultado = await hass.async_add_executor_job(
            _escreve, hass, pessoas
        )
    except Exception:  # noqa: BLE001 - arquivos gerados nao impedem o setup
        _LOGGER.exception("rotina: falha ao gerar dashboard/pacote")
        return False

    for nome_arquivo, resultado in ((ARQUIVO, resultado), (PACOTE, pacote_resultado)):
        if resultado in ("criado", "escrito"):
            _LOGGER.info("rotina: %s %s; reinicie para aplicar", nome_arquivo, resultado)
        elif resultado == "preservado":
            _LOGGER.info(
                "rotina: %s tem edicao manual (sem o marcador) - nao foi tocado",
                nome_arquivo,
            )

    _avisa_pacotes(hass, pessoas, pacote_resultado)
    _registra_painel(hass)
    return resultado in ("criado", "escrito") or pacote_resultado in ("criado", "escrito")


def _avisa_pacotes(
    hass: HomeAssistant, pessoas: list[dict], resultado: str
) -> None:
    """Sem `homeassistant.packages`, o arquivo gerado e ignorado no boot.

    O sinal observavel: o pacote ja existia (nada mudou agora) e mesmo assim os
    helpers nao entraram no estado. Nao ha falso positivo na primeira gravacao.
    """
    if resultado != "igual":
        return
    faltando = [
        p["slug"]
        for p in pessoas
        if hass.states.get(f"input_datetime.{p['slug']}_inicio_dia") is None
    ]
    if not faltando:
        ir.async_delete_issue(hass, DOMAIN, "packages_ausente")
        return
    base = hass.data.setdefault(DOMAIN, {})
    if base.get("aviso_packages"):
        return
    base["aviso_packages"] = True
    _LOGGER.warning(
        "rotina: %s existe mas os helpers de %s nao carregaram. Adicione "
        "`homeassistant: {packages: !include_dir_named packages}` ao "
        "configuration.yaml e reinicie",
        PACOTE,
        ", ".join(faltando),
    )
    try:
        ir.async_create_issue(
            hass,
            DOMAIN,
            "packages_ausente",
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="packages_ausente",
            translation_placeholders={"arquivo": PACOTE},
        )
    except Exception:  # noqa: BLE001 - registro de reparo nao pode derrubar setup
        _LOGGER.debug("rotina: nao consegui criar o reparo packages_ausente", exc_info=True)


async def _reconfigura(hass: HomeAssistant, entry: ConfigEntry) -> None:
    dados = hass.data.get(DOMAIN, {}).get("entries", {}).get(entry.entry_id)
    if dados:
        antigas = set(dados["areas"])
        novas = set(entry.options.get("areas", entry.data["areas"]))
        removidas = antigas - novas
        if removidas:
            registro = er.async_get(hass)
            slug = entry.data["slug"]
            for area in removidas:
                for sufixo in ("semana", "anterior", "total", "minutos"):
                    eid = registro.async_get_entity_id(
                        "number", DOMAIN, f"{slug}_estudo_area_{area}_{sufixo}"
                    )
                    if eid:
                        registro.async_remove(eid)
                eid = registro.async_get_entity_id(
                    "datetime", DOMAIN, f"{slug}_estudo_area_{area}_ultima"
                )
                if eid:
                    registro.async_remove(eid)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    desmontou = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if desmontou:
        base = hass.data.get(DOMAIN, {})
        base.get("by_slug", {}).pop(entry.data["slug"], None)
        base.get("entries", {}).pop(entry.entry_id, None)
        await _atualiza_dashboard(hass, excluir=entry.entry_id)
    return desmontou
