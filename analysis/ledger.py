#!/usr/bin/env python3
"""Le o calendario <slug>/realizado e resume por semana.

Fontes:
  --dir PASTA            le arquivos .ics locais (offline, para teste)
  --base URL --slug NOME le a colecao <NOME>/realizado via CalDAV

Uso:
  ledger.py --dir /tmp/ics
  ledger.py --base http://100.81.206.22:5232 --user eve \
            --password-file /config/.radicale_pass --slug eve --slug ellie
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=-3))  # America/Sao_Paulo, sem horario de verao
FMT_UTC = "%Y%m%dT%H%M%SZ"
FMT_DIA = "%Y%m%d"


# ---------------------------------------------------------------- leitura

def _desdobrar(texto: str) -> list[str]:
    """Junta linhas continuadas do iCalendar (comecam com espaco)."""
    texto = texto.replace("\r\n ", "").replace("\n ", "")
    return [l for l in texto.replace("\r\n", "\n").split("\n") if l.strip()]


def _data(valor: str) -> datetime:
    valor = valor.strip()
    if "T" in valor:
        return datetime.strptime(valor, FMT_UTC).replace(tzinfo=timezone.utc)
    return datetime.strptime(valor, FMT_DIA).replace(tzinfo=timezone.utc)


def parse_ics(texto: str) -> list[dict]:
    eventos: list[dict] = []
    atual: dict | None = None
    for linha in _desdobrar(texto):
        if linha.startswith("BEGIN:VEVENT"):
            atual = {}
        elif linha.startswith("END:VEVENT"):
            if atual and "inicio" in atual:
                atual.setdefault("fim", atual["inicio"])
                eventos.append(atual)
            atual = None
        elif atual is not None and ":" in linha:
            chave, valor = linha.split(":", 1)
            chave = chave.split(";", 1)[0].upper()
            if chave == "SUMMARY":
                atual["summary"] = valor
            elif chave == "UID":
                atual["uid"] = valor
            elif chave == "DTSTART":
                atual["inicio"] = _data(valor)
            elif chave == "DTEND":
                atual["fim"] = _data(valor)
    return eventos


def _auth(user: str, senha: str) -> dict:
    token = base64.b64encode(f"{user}:{senha}".encode()).decode()
    return {"Authorization": "Basic " + token}


def _propfind(url: str, headers: dict) -> list[str]:
    corpo = (
        b'<?xml version="1.0"?>'
        b'<d:propfind xmlns:d="DAV:"><d:prop><d:getetag/></d:prop></d:propfind>'
    )
    req = urllib.request.Request(url, data=corpo, method="PROPFIND", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        xml = r.read().decode("utf-8", "replace")
    return re.findall(r"<[^>]*href[^>]*>([^<]+)</", xml)


def ler_caldav(base: str, slug: str, user: str, senha: str) -> list[dict]:
    headers = _auth(user, senha)
    headers["Depth"] = "1"
    url = base.rstrip("/") + "/" + slug + "/realizado/"
    eventos: list[dict] = []
    for href in _propfind(url, headers):
        if not href.endswith(".ics"):
            continue
        alvo = urllib.parse.urljoin(url, href)
        with urllib.request.urlopen(urllib.request.Request(alvo, headers=_auth(user, senha)), timeout=30) as r:
            eventos.extend(parse_ics(r.read().decode("utf-8", "replace")))
    return eventos


def ler_pasta(pasta: str) -> list[dict]:
    eventos: list[dict] = []
    for caminho in sorted(Path(pasta).glob("*.ics")):
        eventos.extend(parse_ics(caminho.read_text(encoding="utf-8", errors="replace")))
    return eventos


# ---------------------------------------------------------------- contas

def _dominio(summary: str) -> str:
    texto = summary.lower()
    if texto.startswith("resumo"):
        return "resumo"
    if texto.startswith("estudo"):
        return "estudo"
    if texto.startswith("banho"):
        return "banho"
    if texto.startswith("desenho"):
        return "desenho"
    return "outro"


def _area(summary: str) -> str:
    if "-" in summary:
        return summary.split("-", 1)[1].strip() or "?"
    return "?"


def _percentil(valores: list[float], p: float) -> float | None:
    if not valores:
        return None
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, int(round((p / 100) * len(ordenados) + 0.5)) - 1))
    return ordenados[indice]


def _ultimas_semanas(quantidade: int, hoje: datetime) -> list[str]:
    dia = hoje.date()
    segunda = dia - timedelta(days=dia.weekday())
    return [
        (segunda - timedelta(weeks=i)).strftime("%G-W%V")
        for i in range(quantidade - 1, -1, -1)
    ]


def resumo(eventos: list[dict], slug: str, janela: int = 8, hoje: datetime | None = None) -> dict:
    semanas: dict[str, dict] = defaultdict(
        lambda: {"sessoes": 0, "minutos": 0, "areas": defaultdict(int)}
    )
    dominios: dict[str, dict] = defaultdict(lambda: {"sessoes": 0, "minutos": 0})
    dias: set = set()
    duracoes: dict[str, list[int]] = defaultdict(list)

    for ev in eventos:
        inicio = ev["inicio"].astimezone(TZ)
        fim = ev.get("fim", ev["inicio"]).astimezone(TZ)
        minutos = max(0, int(round((fim - inicio).total_seconds() / 60)))
        semana = inicio.strftime("%G-W%V")
        dominio = _dominio(ev.get("summary", ""))
        if dominio == "resumo":
            # linha de total do dia: informacao para a agenda, nao sessao
            continue

        semanas[semana]["sessoes"] += 1
        semanas[semana]["minutos"] += minutos
        dominios[dominio]["sessoes"] += 1
        dominios[dominio]["minutos"] += minutos
        dias.add(inicio.date())
        duracoes[dominio].append(minutos)
        if dominio == "estudo":
            semanas[semana]["areas"][_area(ev.get("summary", ""))] += 1

    lista_dias = sorted(dias)
    maior_intervalo = 0
    for antes, depois in zip(lista_dias, lista_dias[1:]):
        maior_intervalo = max(maior_intervalo, (depois - antes).days - 1)

    estudo_por_semana = {
        chave: sum(semanas[chave]["areas"].values()) for chave in semanas
    }
    chaves_janela = _ultimas_semanas(janela, hoje or datetime.now(TZ))
    serie_janela = [estudo_por_semana.get(chave, 0) for chave in chaves_janela]

    semanas_ord = []
    for chave in sorted(semanas):
        dados = semanas[chave]
        semanas_ord.append(
            {
                "semana": chave,
                "sessoes": dados["sessoes"],
                "minutos": dados["minutos"],
                "areas": dict(dados["areas"]),
            }
        )

    return {
        "slug": slug,
        "eventos": len(eventos),
        "dias_com_evento": len(dias),
        "maior_intervalo_dias": maior_intervalo,
        "dominios": {k: dict(v) for k, v in sorted(dominios.items())},
        "semanas": semanas_ord,
        "estudo": {
            "janela_semanas": janela,
            "sessoes_por_semana": serie_janela,
            "semanas_com_estudo": sum(1 for v in serie_janela if v > 0),
            "p50": _percentil(serie_janela, 50),
            "p60": _percentil(serie_janela, 60),
            "p90": _percentil(serie_janela, 90),
            "duracao_mediana_min": _percentil(duracoes["estudo"], 50),
        },
        "banho": {
            "duracao_mediana_min": _percentil(duracoes["banho"], 50),
        },
    }


def imprimir(res: dict) -> None:
    print(f"== {res['slug']}: {res['eventos']} eventos, {res['dias_com_evento']} dias")
    for dom, dados in res["dominios"].items():
        print(f"   {dom:<7} {dados['sessoes']:>3} sessoes  {dados['minutos']:>5} min")
    for sem in res["semanas"]:
        areas = " ".join(f"{k}:{v}" for k, v in sem["areas"].items())
        print(f"   {sem['semana']}  {sem['sessoes']:>3} sessoes  {sem['minutos']:>5} min  {areas}")
    estudo = res["estudo"]
    print(
        "   estudo: janela %s semanas, %s com estudo | serie %s"
        % (estudo["janela_semanas"], estudo["semanas_com_estudo"], estudo["sessoes_por_semana"])
    )
    print(
        "   estudo/semana p50=%s p60=%s p90=%s | duracao mediana %s min"
        % (estudo["p50"], estudo["p60"], estudo["p90"], estudo["duracao_mediana_min"])
    )
    print(f"   maior intervalo sem evento: {res['maior_intervalo_dias']} dias")


def main() -> int:
    p = argparse.ArgumentParser(description="Resume o ledger de rotina por semana.")
    p.add_argument("--dir", help="pasta com .ics (offline)")
    p.add_argument("--base", help="URL do Radicale")
    p.add_argument("--user", default="eve")
    p.add_argument("--password-file", default="/config/.radicale_pass")
    p.add_argument("--slug", action="append", default=[])
    p.add_argument("--semanas", type=int, default=8, help="tamanho da janela de semanas")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    saida = []
    if args.dir:
        eventos = ler_pasta(args.dir)
        saida.append(resumo(eventos, "local", args.semanas))
    else:
        if not args.base or not args.slug:
            p.error("use --dir ou --base com --slug")
        senha = Path(args.password_file).read_text(encoding="utf-8").strip()
        for slug in args.slug:
            eventos = ler_caldav(args.base, slug, args.user, senha)
            saida.append(resumo(eventos, slug, args.semanas))

    if args.json:
        print(json.dumps(saida, ensure_ascii=False, indent=1, default=str))
    else:
        for res in saida:
            imprimir(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
