import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

_MODULO = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "rotina"
    / "dashboard.py"
)
_SPEC = importlib.util.spec_from_file_location("rotina_dashboard", _MODULO)
_dash = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_dash)

MARCADOR = _dash.MARCADOR
aplicar = _dash.aplicar
bloco = _dash.bloco
e_gerado = _dash.e_gerado
gerar = _dash.gerar
rotulo = _dash.rotulo
texto = _dash.texto

PESSOAS = [
    {
        "slug": "eve",
        "nome": "Eve",
        "areas": ["rust", "godot", "livre"],
        "user_id": "u-eve",
        "hora_banho": True,
    },
    {
        "slug": "lara",
        "nome": "Lara",
        "areas": ["livre"],
        "user_id": None,
        "hora_banho": False,
    },
]


def entidades(card):
    return [e["entity"] for e in card["entities"]]


def cartao(cards, tipo, titulo=None):
    for c in cards:
        if c["type"] != tipo:
            continue
        if titulo is not None and c.get("title") != titulo:
            continue
        return c
    raise AssertionError(f"cartao {tipo} {titulo} nao encontrado")


class TestRotulo(unittest.TestCase):
    def test_capitaliza_e_troca_underscore(self):
        self.assertEqual(rotulo("rust"), "Rust")
        self.assertEqual(rotulo("estudo_livre"), "Estudo livre")


class TestBloco(unittest.TestCase):
    def test_visibilidade_so_com_usuario(self):
        self.assertEqual(
            bloco(**PESSOAS[0])["visibility"],
            [{"condition": "user", "users": ["u-eve"]}],
        )
        self.assertNotIn("visibility", bloco(**PESSOAS[1]))

    def test_titulo_e_slug(self):
        cards = bloco(**PESSOAS[0])["cards"]
        self.assertEqual(cards[0]["heading"], "Eve")
        self.assertEqual(cards[0]["heading_style"], "title")
        primeira_grade = next(c for c in cards if c["type"] == "grid")
        self.assertEqual(primeira_grade["cards"][0]["tap_action"]["data"]["pessoa"], "eve")

    def test_areas_do_proprio_perfil(self):
        eve = bloco(**PESSOAS[0])
        lara = bloco(**PESSOAS[1])
        semana_eve = entidades(cartao(eve["cards"], "entities", "Esta semana"))
        semana_lara = entidades(cartao(lara["cards"], "entities", "Esta semana"))
        self.assertEqual(
            semana_eve,
            [
                "sensor.eve_estudo_semana",
                "number.eve_estudo_area_rust_semana",
                "number.eve_estudo_area_godot_semana",
                "number.eve_estudo_area_livre_semana",
            ],
        )
        self.assertEqual(
            semana_lara,
            ["sensor.lara_estudo_semana", "number.lara_estudo_area_livre_semana"],
        )
        self.assertNotIn("rust", " ".join(semana_lara))

    def test_total_repete_as_areas(self):
        total = entidades(cartao(bloco(**PESSOAS[0])["cards"], "entities",
                                 "Acumulado (nunca diminui)"))
        self.assertIn("number.eve_estudo_area_rust_total", total)
        self.assertIn("number.eve_estudo_area_godot_total", total)

    def test_hora_banho_so_quando_o_helper_existe(self):
        com = entidades(cartao(bloco(**PESSOAS[0])["cards"], "entities", "Ajustes"))
        sem = entidades(cartao(bloco(**PESSOAS[1])["cards"], "entities", "Ajustes"))
        self.assertIn("input_datetime.eve_hora_banho", com)
        self.assertNotIn("input_datetime.lara_hora_banho", sem)

    def test_markdown_aponta_para_o_relatorio_da_pessoa(self):
        markdowns = [c for c in bloco(**PESSOAS[1])["cards"] if c["type"] == "markdown"]
        relatorio = next(m for m in markdowns if "estudo_relatorio" in m["content"])
        self.assertIn("sensor.lara_estudo_relatorio", relatorio["content"])

    def test_resumo_mostra_estado_aberto(self):
        markdowns = [c for c in bloco(**PESSOAS[0])["cards"] if c["type"] == "markdown"]
        resumo = markdowns[0]["content"]
        self.assertIn("datetime.eve_banho_inicio", resumo)
        self.assertIn("datetime.eve_estudo_inicio", resumo)

    def test_banho_rapido_diz_o_que_faz(self):
        markdowns = [c for c in bloco(**PESSOAS[0])["cards"] if c["type"] == "markdown"]
        nota = next(m for m in markdowns if "terminou agora" in m["content"])
        self.assertIn("terminou agora", nota["content"])
        self.assertIn("25 min", nota["content"])

    def test_resumo_explica_banho_aberto_descarta(self):
        markdowns = [c for c in bloco(**PESSOAS[0])["cards"] if c["type"] == "markdown"]
        resumo = markdowns[0]["content"]
        self.assertIn("descarta sem gravar", resumo)

    def test_banho_tem_os_quatro_botoes(self):
        grades = [c for c in bloco(**PESSOAS[0])["cards"] if c["type"] == "grid"]
        self.assertEqual(len(grades), 5)
        self.assertEqual(
            {b["name"] for b in grades[0]["cards"]},
            {"Bebi um copo", "Desfazer copo"},
        )
        banho = {b["name"] for b in grades[4]["cards"]}
        self.assertEqual(
            banho,
            {"Entrei no banho", "Saí do banho", "Banho rápido", "Lavei o cabelo"},
        )


class TestIcones(unittest.TestCase):
    def test_todo_heading_tem_icone(self):
        for card in bloco(**PESSOAS[0])["cards"]:
            if card["type"] == "heading":
                self.assertTrue(
                    card.get("icon", "").startswith("mdi:"),
                    f"heading sem icone: {card['heading']}",
                )

    def test_toda_linha_de_entidade_tem_icone(self):
        for card in bloco(**PESSOAS[0])["cards"]:
            if card["type"] != "entities":
                continue
            for linha in card["entities"]:
                self.assertTrue(
                    linha.get("icon", "").startswith("mdi:"),
                    f"linha sem icone: {linha['entity']}",
                )

    def test_todo_botao_tem_icone(self):
        for card in bloco(**PESSOAS[0])["cards"]:
            for botao in card.get("cards", []) if card["type"] == "grid" else []:
                self.assertTrue(botao.get("icon", "").startswith("mdi:"))

    def test_botoes_principais_mostram_estado(self):
        grades = [c for c in bloco(**PESSOAS[0])["cards"] if c["type"] == "grid"]
        for indice, botao in ((0, 0), (1, 0), (2, 0)):
            principal = grades[indice]["cards"][botao]
            self.assertTrue(principal.get("show_state"), principal["name"])
            self.assertTrue(principal.get("entity", "").startswith(("sensor.", "number.")))

    def test_desfazer_pede_confirmacao(self):
        grades = [c for c in bloco(**PESSOAS[0])["cards"] if c["type"] == "grid"]
        for grade in (grades[0], grades[1]):
            desfazer = grade["cards"][1]
            self.assertIn("confirmation", desfazer, desfazer["name"])


class TestAcao(unittest.TestCase):
    def servicos(self, cards):
        return {
            b["tap_action"]["perform_action"]
            for c in cards
            if c["type"] == "grid"
            for b in c["cards"]
        }

    def test_padrao_chama_a_integracao(self):
        cards = bloco(**PESSOAS[1])["cards"]
        servicos = self.servicos(cards)
        self.assertIn("rotina.agua_registrar", servicos)
        self.assertIn("rotina.cabelo_registrar", servicos)
        self.assertFalse(any(s.startswith("script.") for s in servicos))

    def test_com_scripts_da_casa(self):
        cards = bloco(
            **PESSOAS[1],
            acao=lambda n: f"script.{_dash.SCRIPT_DA_CASA.get(n, n)}",
        )
        servicos = self.servicos(cards["cards"])
        self.assertIn("script.agua_registrar", servicos)
        self.assertIn("script.registrar_cabelo", servicos)
        self.assertIn("script.registrar_banho", servicos)
        self.assertFalse(any(s.startswith("rotina.") for s in servicos))


class TestTexto(unittest.TestCase):
    def test_yaml_valido_com_marcador(self):
        saida = texto(PESSOAS)
        self.assertTrue(saida.startswith(MARCADOR + "\n"))
        self.assertTrue(e_gerado(saida))
        dados = yaml.safe_load(saida)
        vistas = dados["views"]
        self.assertEqual(len(vistas), 1)
        self.assertEqual(vistas[0]["path"], "rotina")
        self.assertEqual(len(vistas[0]["cards"]), 2)

    def test_ordem_das_pessoas_preservada(self):
        dados = yaml.safe_load(texto(PESSOAS))
        titulos = [c["cards"][0]["heading"] for c in dados["views"][0]["cards"]]
        self.assertEqual(titulos, ["Eve", "Lara"])

    def test_sem_pessoas_gera_view_vazia(self):
        dados = yaml.safe_load(texto([]))
        self.assertEqual(dados["views"][0]["cards"], [])

    def test_gerar_nao_muta_entrada(self):
        antes = [dict(p) for p in PESSOAS]
        gerar(PESSOAS)
        self.assertEqual(PESSOAS, antes)


class TestAplicar(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.caminho = str(Path(self.dir.name) / "rotina-dashboard.yaml")

    def tearDown(self):
        self.dir.cleanup()

    def test_cria_quando_nao_existe(self):
        self.assertEqual(aplicar(self.caminho, texto(PESSOAS)), "criado")
        self.assertTrue(e_gerado(Path(self.caminho).read_text(encoding="utf-8")))

    def test_igual_nao_reescreve(self):
        aplicar(self.caminho, texto(PESSOAS))
        self.assertEqual(aplicar(self.caminho, texto(PESSOAS)), "igual")

    def test_reescreve_arquivo_gerado(self):
        aplicar(self.caminho, texto(PESSOAS[:1]))
        self.assertEqual(aplicar(self.caminho, texto(PESSOAS)), "escrito")
        dados = yaml.safe_load(Path(self.caminho).read_text(encoding="utf-8"))
        self.assertEqual(len(dados["views"][0]["cards"]), 2)

    def test_preserva_dashboard_feito_a_mao(self):
        manual = "views:\n  - title: Meu\n"
        Path(self.caminho).write_text(manual, encoding="utf-8")
        self.assertEqual(aplicar(self.caminho, texto(PESSOAS)), "preservado")
        self.assertEqual(Path(self.caminho).read_text(encoding="utf-8"), manual)


if __name__ == "__main__":
    unittest.main()
