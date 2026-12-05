import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

from politica import (  # noqa: E402
    avaliar,
    confianca,
    meta_da_janela,
    metas_antiga,
    metas_exclui,
    metas_nova,
    percentil,
)


class TestPercentil(unittest.TestCase):
    def test_ordem_estatistica(self):
        self.assertEqual(percentil([1, 2, 3, 4], 0.6), 3)

    def test_vazio(self):
        self.assertIsNone(percentil([], 0.6))


class TestMeta(unittest.TestCase):
    def test_janela_de_zeros_cai_no_piso(self):
        self.assertEqual(meta_da_janela([0, 0, 0, 0], anterior=1), 1)

    def test_escalonamento_gradual(self):
        # percentil 5, teto 4 -> 4; mas anterior+1 = 2
        self.assertEqual(meta_da_janela([5, 5, 5, 5], anterior=1), 2)

    def test_teto(self):
        self.assertEqual(meta_da_janela([9, 9, 9, 9], anterior=4), 4)

    def test_janela_vazia(self):
        self.assertEqual(meta_da_janela([], anterior=3), 1)


class TestPoliticas(unittest.TestCase):
    def test_antiga_zeros_entram(self):
        serie = [0, 0, 0, 0, 4, 4, 4, 4]
        metas = metas_antiga(serie, inicio=4)
        # janela em i=4 e toda zero -> meta 1
        self.assertEqual(metas[4][0], 1)

    def test_nova_espera_semanas_com_sessao(self):
        serie = [1, 1, 1, 1, 1]
        metas = metas_nova(serie, recal=3)
        self.assertNotIn(0, metas)
        self.assertNotIn(1, metas)
        self.assertIn(2, metas)

    def test_nova_sem_sessao_nao_tem_meta(self):
        self.assertEqual(metas_nova([0, 0, 0, 0], recal=3), {})

    def test_exclui_nao_conta_zeros_do_gap(self):
        serie = [3, 3, 3, 0, 0, 0, 3]
        metas = metas_exclui(serie, gap_ini=3, gap_fim=6, inicio=6, minimo=3)
        self.assertIn(6, metas)
        # janela usa [3,3,3] (nao [3,0,0,0]); 3 vira 2 pelo escalonamento gradual
        self.assertEqual(metas[6][0], 2)

    def test_exclui_sem_semanas_suficientes(self):
        serie = [0, 0, 0, 3]
        metas = metas_exclui(serie, gap_ini=0, gap_fim=3, inicio=3, minimo=3)
        self.assertNotIn(3, metas)


class TestConfiancaEAvaliacao(unittest.TestCase):
    def test_confianca(self):
        self.assertEqual(confianca(2), "ainda nao sei")
        self.assertEqual(confianca(3), "ok")

    def test_avaliar_conta_so_semana_com_meta(self):
        serie = [0, 1, 5]
        metas = {1: (2, 0), 2: (2, 0)}
        r = avaliar(serie, metas)
        self.assertEqual(r["semanas_com_meta"], 2)
        self.assertEqual(r["falhas"], 1)  # semana 1: 1 < 2 falha; semana 2: 5 >= 2 ok
        self.assertEqual(r["taxa_falha"], 0.5)


if __name__ == "__main__":
    unittest.main()
