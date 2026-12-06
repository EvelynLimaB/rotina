import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

from ledger import TZ, parse_ics, resumo  # noqa: E402

HOJE = datetime(2026, 12, 5, 12, 0, tzinfo=TZ)

ICS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:a
DTSTAMP:20261205T000000Z
DTSTART:20261205T030000Z
DTEND:20261205T034000Z
SUMMARY:Estudo - rust
END:VEVENT
BEGIN:VEVENT
UID:b
DTSTAMP:20261205T120000Z
DTSTART:20261205T100000Z
DTEND:20261205T102000Z
SUMMARY:Banho
END:VEVENT
END:VCALENDAR
"""

FOLDED = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:c
DTSTART:20261201T120000Z
DTEND:20261201T123000Z
SUMMARY:Estudo - rus
 t
END:VEVENT
END:VCALENDAR
"""

RESUMO_ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:d
DTSTART:20261205T120000Z
DTEND:20261205T120000Z
SUMMARY:Resumo: desenho — 2 h 10
END:VEVENT
BEGIN:VEVENT
UID:e
DTSTART:20261205T140000Z
DTEND:20261205T150000Z
SUMMARY:Desenho
END:VEVENT
END:VCALENDAR
"""


class TestParse(unittest.TestCase):
    def test_le_dois_eventos(self):
        eventos = parse_ics(ICS)
        self.assertEqual(len(eventos), 2)
        self.assertEqual(eventos[0]["summary"], "Estudo - rust")
        self.assertEqual(eventos[1]["summary"], "Banho")

    def test_linha_continuada(self):
        eventos = parse_ics(FOLDED)
        self.assertEqual(eventos[0]["summary"], "Estudo - rust")

    def test_duracao(self):
        eventos = parse_ics(ICS)
        self.assertEqual(int((eventos[0]["fim"] - eventos[0]["inicio"]).total_seconds() / 60), 40)


class TestResumo(unittest.TestCase):
    def test_contagens_por_dominio(self):
        r = resumo(parse_ics(ICS), "teste")
        self.assertEqual(r["eventos"], 2)
        self.assertEqual(r["dominios"]["estudo"]["sessoes"], 1)
        self.assertEqual(r["dominios"]["banho"]["sessoes"], 1)
        self.assertEqual(r["dominios"]["estudo"]["minutos"], 40)
        self.assertEqual(r["dominios"]["banho"]["minutos"], 20)

    def test_agrupa_na_semana(self):
        r = resumo(parse_ics(ICS), "teste")
        self.assertEqual(len(r["semanas"]), 1)
        self.assertEqual(r["semanas"][0]["semana"], "2026-W49")
        self.assertEqual(r["semanas"][0]["sessoes"], 2)
        self.assertEqual(r["semanas"][0]["areas"]["rust"], 1)

    def test_resumo_de_desenho_nao_conta_como_sessao(self):
        r = resumo(parse_ics(RESUMO_ICS), "teste")
        self.assertEqual(r["eventos"], 2)
        self.assertNotIn("resumo", r["dominios"])
        self.assertEqual(r["dominios"]["desenho"]["sessoes"], 1)
        self.assertEqual(r["dominios"]["desenho"]["minutos"], 60)

    def test_intervalo_entre_dias(self):
        eventos = parse_ics(ICS)
        eventos.append(
            {
                "summary": "Estudo - livre",
                "inicio": eventos[0]["inicio"] + timedelta(days=4),
                "fim": eventos[0]["fim"] + timedelta(days=4),
            }
        )
        r = resumo(eventos, "teste")
        self.assertEqual(r["maior_intervalo_dias"], 3)

    def test_percentis_com_poucas_semanas(self):
        r = resumo(parse_ics(ICS), "teste", janela=1, hoje=HOJE)
        self.assertEqual(r["estudo"]["p50"], 1)
        self.assertEqual(r["estudo"]["p90"], 1)

    def test_janela_inclui_semana_vazia(self):
        r = resumo(parse_ics(ICS), "teste", janela=2, hoje=HOJE)
        self.assertEqual(len(r["estudo"]["sessoes_por_semana"]), 2)
        self.assertEqual(r["estudo"]["sessoes_por_semana"], [0, 1])
        self.assertEqual(r["estudo"]["semanas_com_estudo"], 1)

    def test_vazio(self):
        r = resumo([], "teste", janela=1, hoje=HOJE)
        self.assertEqual(r["eventos"], 0)
        self.assertEqual(r["estudo"]["p50"], 0)


if __name__ == "__main__":
    unittest.main()
