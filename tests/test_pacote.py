import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

import yaml

_PASTA = Path(__file__).resolve().parents[1] / "custom_components" / "rotina"

# pacote.py importa dashboard.py de forma relativa: monta um pacote sintetico
# para nao carregar o __init__.py da integracao (que depende do Home Assistant).
_PKG = types.ModuleType("rotina_mod")
_PKG.__path__ = [str(_PASTA)]
sys.modules["rotina_mod"] = _PKG
for _nome in ("dashboard", "pacote"):
    _spec = importlib.util.spec_from_file_location(
        f"rotina_mod.{_nome}", _PASTA / f"{_nome}.py"
    )
    _modulo = importlib.util.module_from_spec(_spec)
    sys.modules[f"rotina_mod.{_nome}"] = _modulo
    _spec.loader.exec_module(_modulo)

_dash = sys.modules["rotina_mod.dashboard"]
_pac = sys.modules["rotina_mod.pacote"]

MARCADOR = _pac.MARCADOR
gerar = _pac.gerar
texto = _pac.texto

PESSOAS = [
    {"slug": "eve", "nome": "Eve", "notify": "mobile_app_eve_tab"},
    {"slug": "lara", "nome": "Lara", "notify": None},
]


class TestHelpers(unittest.TestCase):
    def test_helpers_para_toda_pessoa_mesmo_sem_aviso(self):
        dados = gerar(PESSOAS)
        assert set(dados["input_datetime"]) == {
            "eve_inicio_dia",
            "eve_hora_banho",
            "eve_desenho_resumo",
            "lara_inicio_dia",
            "lara_hora_banho",
            "lara_desenho_resumo",
        }
        self.assertEqual(dados["input_datetime"]["lara_inicio_dia"]["initial"], "04:00:00")
        self.assertEqual(dados["input_datetime"]["lara_hora_banho"]["initial"], "21:00:00")

    def test_sem_aviso_so_o_resumo_do_desenho(self):
        dados = gerar([{"slug": "lara", "nome": "Lara", "notify": None}])
        ids = [a["id"] for a in dados["automation"]]
        self.assertEqual(
            ids, ["rotina_lara_desenho_resumo", "rotina_lara_desenho_webhook"]
        )
        self.assertIn("input_number", dados)


class TestAutomacoes(unittest.TestCase):
    def setUp(self):
        self.dados = gerar(PESSOAS)
        self.ids = [a["id"] for a in self.dados["automation"]]

    def test_lembretes_por_pessoa_com_aviso(self):
        self.assertIn("rotina_eve_lembrete_agua", self.ids)
        self.assertIn("rotina_eve_lembrete_banho", self.ids)
        self.assertIn("rotina_eve_lembrete_cabelo", self.ids)
        self.assertIn("rotina_eve_lembrete_dente", self.ids)
        self.assertIn("rotina_eve_banho_aberto", self.ids)
        self.assertIn("rotina_eve_estudo_aberto", self.ids)
        self.assertFalse(
            any(i.startswith("rotina_lara_") and "desenho" not in i for i in self.ids)
        )

    def test_lembrete_de_escovacao(self):
        dente = next(
            a for a in self.dados["automation"] if a["id"] == "rotina_eve_lembrete_dente"
        )
        self.assertEqual(
            dente["triggers"][0],
            {"trigger": "time", "at": "input_datetime.eve_hora_banho"},
        )
        self.assertIn("number.eve_dente_hoje", dente["conditions"][0]["value_template"])
        acoes = dente["actions"][0]["data"]["data"]["actions"]
        self.assertEqual(
            acoes[0], {"action": "REGISTRAR_DENTE:eve", "title": "Escovei"}
        )

    def test_watchdog_do_banho_botao_descarta(self):
        banho = next(a for a in self.dados["automation"] if a["id"] == "rotina_eve_banho_aberto")
        gatilho = banho["triggers"][0]
        self.assertEqual(gatilho["entity_id"], "datetime.eve_banho_inicio")
        self.assertEqual(gatilho["for"], "02:00:00")
        acoes = banho["actions"][0]["data"]["data"]["actions"]
        self.assertEqual(acoes[0]["action"], "BANHO_DESCARTAR:eve")

    def test_watchdog_do_estudo_botao_encerra(self):
        estudo = next(a for a in self.dados["automation"] if a["id"] == "rotina_eve_estudo_aberto")
        gatilho = estudo["triggers"][0]
        self.assertEqual(gatilho["entity_id"], "text.eve_estudo_area_ativa")
        self.assertEqual(gatilho["for"], "03:00:00")
        acoes = estudo["actions"][0]["data"]["data"]["actions"]
        self.assertEqual(acoes[0]["action"], "ESTUDO_ENCERRAR:eve")

    def test_ids_unicos(self):
        self.assertEqual(len(self.ids), len(set(self.ids)))

    def test_um_unico_tratador(self):
        tratadores = [i for i in self.ids if i == "rotina_acao_notificacao"]
        self.assertEqual(len(tratadores), 1)

    def test_alvo_notify(self):
        agua = next(a for a in self.dados["automation"] if a["id"].endswith("lembrete_agua"))
        alvos = [x["action"] for x in agua["actions"] if "action" in x]
        self.assertIn("notify.mobile_app_eve_tab", alvos)

    def test_botao_carrega_o_slug(self):
        agua = next(a for a in self.dados["automation"] if a["id"].endswith("lembrete_agua"))
        notificacao = agua["actions"][-1]["data"]["data"]["actions"]
        self.assertEqual(notificacao[0]["action"], "REGISTRAR_AGUA:eve")

    def test_tratador_chama_os_servicos_da_integracao(self):
        tratador = next(
            a for a in self.dados["automation"] if a["id"] == "rotina_acao_notificacao"
        )
        escolhas = tratador["actions"][-1]["choose"]
        servicos = {c["sequence"][0]["action"] for c in escolhas}
        self.assertEqual(
            servicos,
            {
                "rotina.agua_registrar",
                "rotina.banho_registrar",
                "rotina.cabelo_registrar",
                "rotina.dente_escovar",
                "rotina.banho_descartar",
                "rotina.estudo_encerrar",
            },
        )

    def test_tratador_respeita_os_scripts_da_casa(self):
        from importlib import util as u

        spec = u.spec_from_file_location("rotina_dashboard", _PASTA / "dashboard.py")
        dash = u.module_from_spec(spec)
        spec.loader.exec_module(dash)

        dados = gerar(
            PESSOAS,
            lambda n: (
                f"script.{dash.SCRIPT_DA_CASA[n]}"
                if n in dash.SCRIPT_DA_CASA
                else f"rotina.{n}"
            ),
        )
        tratador = next(
            a for a in dados["automation"] if a["id"] == "rotina_acao_notificacao"
        )
        escolhas = tratador["actions"][-1]["choose"]
        servicos = {c["sequence"][0]["action"] for c in escolhas}
        self.assertEqual(
            servicos,
            {
                "script.agua_registrar",
                "script.registrar_banho",
                "script.registrar_cabelo",
                "script.dente_escovar",
                "rotina.banho_descartar",
                "script.estudo_encerrar",
            },
        )

    def test_janela_cobre_a_virada_da_meia_noite(self):
        agua = next(a for a in self.dados["automation"] if a["id"].endswith("lembrete_agua"))
        template = agua["conditions"][0]["value_template"]
        self.assertIn("ini <= h < fim", template)
        self.assertIn("h >= ini or h < fim", template)


class TestTexto(unittest.TestCase):
    def test_yaml_valido_sem_placeholder(self):
        saida = texto(PESSOAS)
        self.assertTrue(saida.startswith(MARCADOR))
        self.assertNotIn("<slug>", saida)
        self.assertNotIn("<dispositivo>", saida)
        dados = yaml.safe_load(saida)
        self.assertIn("input_datetime", dados)
        self.assertIn("automation", dados)

    def test_aplicar_reaproveitado_cria_pasta(self):
        from importlib import util as u

        spec = u.spec_from_file_location(
            "rotina_dashboard",
            _PASTA / "dashboard.py",
        )
        dashboard = u.module_from_spec(spec)
        spec.loader.exec_module(dashboard)

        with tempfile.TemporaryDirectory() as raiz:
            caminho = str(Path(raiz) / "packages" / "rotina.yaml")
            self.assertEqual(dashboard.aplicar(caminho, texto(PESSOAS)), "criado")
            self.assertTrue(Path(caminho).exists())


if __name__ == "__main__":
    unittest.main()
