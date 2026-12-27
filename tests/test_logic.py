import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "rotina"))

from logic import (  # noqa: E402
    areas_de_chaves,
    decidir_corrente,
    dia_logico,
    minutos_entre,
    minutos_sessao,
    normalizar_areas,
    novo_agua,
)


class TestNormalizarAreas(unittest.TestCase):
    def test_espaco_acento_maiuscula(self):
        self.assertEqual(
            normalizar_areas("Inglês, Matemática, Programação de jogos"),
            ["ingles", "matematica", "programacao_de_jogos"],
        )

    def test_deduplica_e_ignora_vazios(self):
        self.assertEqual(normalizar_areas(" rust, RUST , , godot "), ["rust", "godot"])

    def test_texto_vazio_devolve_lista_vazia(self):
        self.assertEqual(normalizar_areas(""), [])
        self.assertEqual(normalizar_areas(" , , "), [])

    def test_aceita_lista_do_seletor(self):
        self.assertEqual(
            normalizar_areas(["Inglês", "Matemática", "Programação de jogos"]),
            ["ingles", "matematica", "programacao_de_jogos"],
        )
        self.assertEqual(normalizar_areas([]), [])


class TestDiaLogico(unittest.TestCase):
    def test_antes_do_corte_pertence_ao_dia_anterior(self):
        agora = datetime(2026, 12, 5, 3, 0)  # 03:00, corte 04:00
        dia, corte = dia_logico(agora, 4, 0)
        self.assertEqual(dia, date(2026, 12, 4))
        self.assertEqual(corte.hour, 4)

    def test_depois_do_corte_pertence_ao_dia(self):
        agora = datetime(2026, 12, 5, 9, 0)
        dia, _ = dia_logico(agora, 4, 0)
        self.assertEqual(dia, date(2026, 12, 5))

    def test_exatamente_no_corte_pertence_ao_dia(self):
        agora = datetime(2026, 12, 5, 4, 0)
        dia, _ = dia_logico(agora, 4, 0)
        self.assertEqual(dia, date(2026, 12, 5))

    def test_corte_nunca_fica_no_futuro(self):
        """Entre 00:00 e o corte, o corte devolvido era o de hoje (no futuro),
        e todo toque virava 'primeiro do dia'."""
        agora = datetime(2026, 12, 5, 3, 0)
        dia, corte = dia_logico(agora, 4, 0)
        self.assertLessEqual(corte, agora)
        self.assertEqual(corte.date(), dia)


class TestAgua(unittest.TestCase):
    def test_primeiro_copo_do_dia_zera(self):
        self.assertEqual(novo_agua(210, 1500, date(2026, 12, 4), date(2026, 12, 5)), 210)

    def test_mesmo_dia_soma(self):
        self.assertEqual(novo_agua(210, 420, date(2026, 12, 5), date(2026, 12, 5)), 630)

    def test_sem_registro_anterior_zera(self):
        self.assertEqual(novo_agua(210, 1500, None, date(2026, 12, 5)), 210)


class TestMinutos(unittest.TestCase):
    def test_arredonda(self):
        inicio = datetime(2026, 12, 5, 10, 0, 0)
        self.assertEqual(minutos_entre(inicio, inicio + timedelta(seconds=100)), 2)

    def test_sessao_normal(self):
        inicio = datetime(2026, 12, 5, 10, 0)
        self.assertEqual(minutos_sessao(inicio, inicio + timedelta(minutes=45)), 45)

    def test_sessao_longa_vira_zero(self):
        inicio = datetime(2026, 12, 5, 10, 0)
        self.assertEqual(minutos_sessao(inicio, inicio + timedelta(hours=11)), 0)

    def test_fim_antes_do_inicio_vira_zero(self):
        inicio = datetime(2026, 12, 5, 10, 0)
        self.assertEqual(minutos_sessao(inicio, inicio - timedelta(minutes=5)), 0)


class TestCorrente(unittest.TestCase):
    def test_consecutivo_aumenta(self):
        nova, folgas, recorde, quebrou = decidir_corrente(5, 10, 0, 0)
        self.assertEqual((nova, folgas, recorde, quebrou), (6, 0, 10, False))

    def test_uma_folga_segura_a_corrente(self):
        # lacuna de 1 dia com 1 folga disponivel: nao quebra, consome a folga
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 0, 1)
        self.assertFalse(quebrou)
        self.assertEqual(nova, 6)
        self.assertEqual(folgas, 1)

    def test_lacuna_maior_quebra(self):
        nova, folgas, recorde, quebrou = decidir_corrente(5, 10, 0, 2)
        self.assertTrue(quebrou)
        self.assertEqual(nova, 1)
        self.assertEqual(folgas, 0)
        self.assertEqual(recorde, 10)

    def test_folga_ja_usada_quebra_com_qualquer_lacuna(self):
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 1, 1)
        self.assertTrue(quebrou)
        self.assertEqual(nova, 1)
        self.assertEqual(folgas, 1)

    def test_recorde_acompanha_corrente_que_cresce(self):
        _, _, recorde, _ = decidir_corrente(10, 3, 0, 0)
        self.assertEqual(recorde, 11)


class TestAreas(unittest.TestCase):
    def test_extrai_apenas_semana(self):
        chaves = [
            "estudo_area_rust_semana",
            "estudo_area_rust_total",
            "estudo_area_rust_minutos",
            "estudo_minutos_semana",
            "agua_hoje",
        ]
        self.assertEqual(areas_de_chaves(chaves), ["rust"])

    def test_multiplas_areas(self):
        chaves = ["estudo_area_rust_semana", "estudo_area_livre_semana"]
        self.assertCountEqual(areas_de_chaves(chaves), ["rust", "livre"])


class TestFronteirasSessao(unittest.TestCase):
    """Sobreviventes de mutacao: os limites de 0 e 600 nao estavam testados."""

    def test_exatamente_600_minutos_vale_600(self):
        inicio = datetime(2026, 12, 5, 8, 0)
        self.assertEqual(minutos_sessao(inicio, inicio + timedelta(minutes=600)), 600)

    def test_601_minutos_vale_zero(self):
        inicio = datetime(2026, 12, 5, 8, 0)
        self.assertEqual(minutos_sessao(inicio, inicio + timedelta(minutes=601)), 0)

    def test_602_minutos_vale_zero(self):
        inicio = datetime(2026, 12, 5, 8, 0)
        self.assertEqual(minutos_sessao(inicio, inicio + timedelta(minutes=602)), 0)

    def test_zero_minutos(self):
        inicio = datetime(2026, 12, 5, 8, 0)
        self.assertEqual(minutos_sessao(inicio, inicio), 0)

    def test_um_minuto(self):
        inicio = datetime(2026, 12, 5, 8, 0)
        self.assertEqual(minutos_sessao(inicio, inicio + timedelta(minutes=1)), 1)

    def test_negativo_vale_zero(self):
        inicio = datetime(2026, 12, 5, 8, 0)
        self.assertEqual(minutos_sessao(inicio, inicio - timedelta(minutes=1)), 0)


class TestFronteirasCorrente(unittest.TestCase):
    """Sobreviventes de mutacao: fronteiras de `lacuna` e `usadas`."""

    def test_lacuna_zero_nao_quebra(self):
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 0, 0)
        self.assertEqual((nova, folgas, quebrou), (6, 0, False))

    def test_lacuna_um_com_folga_nao_quebra(self):
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 0, 1)
        self.assertEqual((nova, folgas, quebrou), (6, 1, False))

    def test_lacuna_dois_quebra(self):
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 0, 2)
        self.assertEqual((nova, folgas, quebrou), (1, 0, True))

    def test_folga_ja_usada_nao_cobre(self):
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 1, 1)
        self.assertEqual((nova, folgas, quebrou), (1, 1, True))

    def test_recorde_acompanha_a_corrente(self):
        _, _, recorde, _ = decidir_corrente(12, 10, 0, 0)
        self.assertEqual(recorde, 13)

    def test_lacuna_zero_com_folgas_esgotadas(self):
        """Com 2 folgas usadas, 1 - usadas e negativo: lacuna 0 nao quebra."""
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 2, 0)
        self.assertEqual((nova, folgas, quebrou), (6, 2, False))

    def test_folgas_esgotadas_quebram_com_um_dia(self):
        nova, folgas, _, quebrou = decidir_corrente(5, 10, 2, 1)
        self.assertEqual((nova, folgas, quebrou), (1, 2, True))


if __name__ == "__main__":
    unittest.main()
