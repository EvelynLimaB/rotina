"""Configura `homeassistant.packages` no configuration.yaml quando falta.

A integracao gera /config/packages/rotina.yaml, mas o Home Assistant so le a
pasta packages/ se o configuration.yaml tiver `homeassistant: packages:
!include_dir_named packages`. Num HA novo isso nao existe; em vez de mandar a
pessoa editar YAML, a integracao acrescenta a linha (com backup e validacao).
"""
from __future__ import annotations

import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.util.yaml import load_yaml

INCLUDE = "packages: !include_dir_named packages"
_BLOCO_HA = re.compile(r"^homeassistant\s*:\s*(#.*)?$")
_PACKAGES = re.compile(r"^\s*packages\s*:")


def inserir_packages(texto: str) -> str | None:
    """Devolve o configuration.yaml com `packages` no bloco homeassistant.

    None = nao da para editar com seguranca (homeassistant inline, `packages`
    ja presente em outro lugar, etc.).
    """
    linhas = texto.splitlines(keepends=True)
    idx = next(
        (i for i, ln in enumerate(linhas) if _BLOCO_HA.match(ln.rstrip("\r\n"))),
        None,
    )
    if idx is not None:
        indent = "  "
        achou_indent = False
        for j in range(idx + 1, len(linhas)):
            ln = linhas[j]
            if not ln.strip() or ln.lstrip().startswith("#"):
                continue
            if not ln[0].isspace():
                break
            if _PACKAGES.match(ln):
                return None
            if not achou_indent:
                indent = re.match(r"^(\s+)", ln).group(1)
                achou_indent = True
        if not linhas[idx].endswith("\n"):
            linhas[idx] += "\n"
        linhas.insert(idx + 1, f"{indent}{INCLUDE}\n")
        return "".join(linhas)

    if any(re.match(r"^homeassistant\s*:", ln) for ln in linhas):
        return None
    if any(_PACKAGES.match(ln) for ln in linhas):
        return None

    base = texto
    if base and not base.endswith("\n"):
        base += "\n"
    if base and not base.endswith("\n\n"):
        base += "\n"
    return base + f"homeassistant:\n  {INCLUDE}\n"


def configurado(hass: HomeAssistant) -> bool:
    caminho = Path(hass.config.path("configuration.yaml"))
    if not caminho.exists():
        return False
    try:
        cfg = load_yaml(str(caminho))
    except Exception:  # noqa: BLE001 - YAML com tag desconhecida: olha o texto
        texto = caminho.read_text(encoding="utf-8", errors="replace")
        return bool(re.search(r"(?m)^\s*packages\s*:", texto))
    ha = cfg.get("homeassistant") if isinstance(cfg, dict) else None
    return isinstance(ha, dict) and ha.get("packages") is not None


def garantir(hass: HomeAssistant) -> tuple[str, str]:
    """Devolve (estado, nome_do_backup).

    estado: `ok` (ja configurado), `editado` (acrescentou a linha) ou
    `falhou` (nao deu para editar com seguranca). O backup fica em
    /config/backups/<data>-pre-rotina-packages/configuration.yaml.
    """
    if configurado(hass):
        return "ok", ""
    caminho = Path(hass.config.path("configuration.yaml"))
    if not caminho.exists():
        return "falhou", ""
    try:
        Path(hass.config.path("packages")).mkdir(parents=True, exist_ok=True)
        texto = caminho.read_text(encoding="utf-8")
        novo = inserir_packages(texto)
        if novo is None:
            return "falhou", ""
        nome_backup = f"{datetime.now():%Y%m%d-%H%M%S}-pre-rotina-packages"
        pasta_backup = Path(hass.config.path("backups")) / nome_backup
        pasta_backup.mkdir(parents=True, exist_ok=True)
        shutil.copy2(caminho, pasta_backup / "configuration.yaml")
        tmp = caminho.with_name("configuration.rotina.tmp.yaml")
        tmp.write_text(novo, encoding="utf-8")
        try:
            load_yaml(str(tmp))
        except Exception:  # noqa: BLE001 - nao grava config que nao parseia
            tmp.unlink(missing_ok=True)
            return "falhou", ""
        os.replace(tmp, caminho)
        return "editado", nome_backup
    except Exception:  # noqa: BLE001 - falha de IO/parse vira reparo
        return "falhou", ""
