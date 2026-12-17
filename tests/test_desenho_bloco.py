"""Juncao de blocos de desenho em sessao (services._aplicar_bloco).

services.py depende do Home Assistant e do voluptuous. Estes testes montam um
pacote sintetico (mesmo truque de test_pacote.py) e, quando as bibliotecas nao
estao instaladas, stubs minimos de `homeassistant.*` e `voluptuous`.
"""

import importlib.util
import json
import sys
import types
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PASTA = Path(__file__).resolve().parents[1] / "custom_components" / "rotina"


@contextmanager
def _sem_sombra_no_path():
    """`custom_components/rotina` sombreia a stdlib (select.py, text.py) quando
    entra no sys.path, como outros testes da suite fazem. Remove so no import."""
    alvo = _PASTA.resolve()
    removidos = []
    for entrada in list(sys.path):
        try:
            if Path(entrada or ".").resolve() == alvo:
                removidos.append(entrada)
        except OSError:
            continue
    for entrada in removidos:
        sys.path.remove(entrada)
    try:
        yield
    finally:
        sys.path.extend(removidos)

DOC = (
    "content://com.android.externalstorage.documents/document/"
    "primary%3ADocuments%2FDesenhos%2FUntitled.kra (1)"
)


# ------------------------------------------------------------------ stubs

def _stub_voluptuous() -> None:
    try:
        import voluptuous  # noqa: F401
    except Exception:  # noqa: BLE001
        vol = types.ModuleType("voluptuous")

        class _Chave:
            def __init__(self, nome):
                self.nome = nome

        class _Schema:
            def __init__(self, campos=None):
                self.campos = dict(campos or {})

            def extend(self, campos):
                novo = dict(self.campos)
                novo.update(campos)
                return _Schema(novo)

            def __call__(self, valor):
                return valor

        vol.Schema = _Schema
        vol.Required = lambda nome, **kw: _Chave(nome)
        vol.Optional = lambda nome, **kw: _Chave(nome)
        vol.Coerce = lambda tipo: tipo
        vol.Invalid = ValueError
        sys.modules["voluptuous"] = vol


TZ = timezone(timedelta(hours=-3))


def _stub_homeassistant() -> None:
    try:
        import homeassistant.util.dt  # noqa: F401
    except Exception:  # noqa: BLE001
        for nome in (
            "homeassistant",
            "homeassistant.core",
            "homeassistant.exceptions",
            "homeassistant.util",
            "homeassistant.util.dt",
        ):
            sys.modules.setdefault(nome, types.ModuleType(nome))

        core = sys.modules["homeassistant.core"]
        core.HomeAssistant = type("HomeAssistant", (), {})
        core.ServiceCall = type("ServiceCall", (), {})

        exc = sys.modules["homeassistant.exceptions"]
        exc.ServiceValidationError = type("ServiceValidationError", (Exception,), {})

        util = sys.modules["homeassistant.util"]
        dt_mod = sys.modules["homeassistant.util.dt"]
        dt_mod.DEFAULT_TIME_ZONE = TZ
        dt_mod.now = lambda: datetime.now(TZ)
        dt_mod.as_local = lambda valor: valor.astimezone(TZ)
        util.dt = dt_mod

        sys.modules["homeassistant"].core = core
        sys.modules["homeassistant"].util = util


# ----------------------------------------------------- pacote sintetico

def _carregar(nome: str, caminho: Path):
    spec = importlib.util.spec_from_file_location(f"rotina_svc.{nome}", caminho)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[f"rotina_svc.{nome}"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


_stub_voluptuous()
_stub_homeassistant()

_PKG = types.ModuleType("rotina_svc")
_PKG.__path__ = [str(_PASTA)]
sys.modules["rotina_svc"] = _PKG

with _sem_sombra_no_path():
    try:
        _carregar("const", _PASTA / "const.py")
    except Exception:  # noqa: BLE001 - const pode exigir HA; usa o minimo
        sys.modules.pop("rotina_svc.const", None)
        _const = types.ModuleType("rotina_svc.const")
        _const.DOMAIN = "rotina"
        _const.NUMBERS = {}
        _const.TEXTS = []
        sys.modules["rotina_svc.const"] = _const

    _carregar("logic", _PASTA / "logic.py")
    _svc = _carregar("services", _PASTA / "services.py")

_aplicar_bloco = _svc._aplicar_bloco
_chave_doc = _svc._chave_doc


def _rodar(coro):
    with _sem_sombra_no_path():
        import asyncio

        return asyncio.run(coro)


# --------------------------------------------------------- d/hass falsos

class _Entidade:
    def __init__(self, valor=None):
        self.native_value = valor

    async def async_set_native_value(self, valor):
        self.native_value = valor

    async def async_set_value(self, valor):
        self.native_value = valor


class _Estados:
    def get(self, entity_id):  # input_datetime ausente -> padrao (4, 0)
        return None


class _Hass:
    def __init__(self):
        self.states = _Estados()

    def async_create_task(self, coro):
        coro.close()

    async def async_add_executor_job(self, *args):  # nunca chamado: _espelhar e falso
        raise AssertionError("_espelhar nao deveria tocar no calendario")


def _d_fake() -> dict:
    return {
        "entities": {
            "desenho_minutos_hoje": _Entidade(0.0),
            "desenho_dia": _Entidade(None),
            "desenho_ultima": _Entidade(None),
            "desenho_uids": _Entidade(""),
            "desenho_sessao": _Entidade(""),
        }
    }


class TestAplicarBloco(unittest.TestCase):
    def setUp(self):
        self.hass = _Hass()
        self.d = _d_fake()
        self.espelhos = []
        self._espelhar_original = _svc._espelhar

        async def _espelhar_falso(hass, slug, resumo, dur, uid=None,
                                  inicio_ts=None, fim_ts=None, aguardar=False):
            self.espelhos.append(
                {
                    "slug": slug,
                    "resumo": resumo,
                    "dur": dur,
                    "uid": uid,
                    "inicio_ts": inicio_ts,
                    "fim_ts": fim_ts,
                }
            )

        _svc._espelhar = _espelhar_falso
        self.addCleanup(setattr, _svc, "_espelhar", self._espelhar_original)

    # -- atalhos -------------------------------------------------------
    def _ent(self, chave):
        return self.d["entities"][chave].native_value

    def _sessao(self):
        return json.loads(self._ent("desenho_sessao"))

    def _bloco(self, inicio, fim, segundos, doc=DOC):
        return _rodar(
            _aplicar_bloco(self.hass, "eve", self.d, doc, inicio, fim, segundos, None)
        )

    # -- testes --------------------------------------------------------
    def test_tres_blocos_duas_sessoes_e_extensao(self):
        # bloco 1: 25 s
        self.assertTrue(self._bloco(1765043487, 1765043512, 25))
        sessao = self._sessao()
        self.assertEqual(sessao["d"], _chave_doc(DOC))
        self.assertEqual(sessao["i"], 1765043487)
        self.assertEqual(sessao["f"], 1765043512)
        self.assertEqual(sessao["s"], 25)
        uid_1 = sessao["u"]
        self.assertTrue(uid_1.startswith("nanquim-"))
        self.assertLess(len(self._ent("desenho_sessao")), 255)

        # bloco 2: gap de 214 s (> 180) -> sessao nova
        self.assertTrue(self._bloco(1765043726, 1765043762, 35))
        sessao = self._sessao()
        self.assertEqual(sessao["i"], 1765043726)
        self.assertEqual(sessao["f"], 1765043762)
        self.assertEqual(sessao["s"], 35)
        uid_2 = sessao["u"]
        self.assertNotEqual(uid_2, uid_1)
        self.assertLess(len(self._ent("desenho_sessao")), 255)

        # bloco 3: gap de 18 s -> estende a sessao do bloco 2
        self.assertTrue(self._bloco(1765043780, 1765043820, 40))
        sessao = self._sessao()
        self.assertEqual(sessao["u"], uid_2, "mesmo evento/uid da sessao")
        self.assertEqual(sessao["i"], 1765043726, "inicio da sessao preservado")
        self.assertEqual(sessao["f"], 1765043820)
        self.assertEqual(sessao["s"], 75, "35 s + 40 s")
        self.assertLess(len(self._ent("desenho_sessao")), 255)

        # a reescrita usa o mesmo uid nas chamadas 2 e 3
        self.assertEqual(self.espelhos[1]["uid"], self.espelhos[2]["uid"])
        self.assertEqual(self.espelhos[2]["dur"], 75 // 60)
        self.assertEqual(self.espelhos[2]["inicio_ts"], 1765043726)
        self.assertEqual(self.espelhos[2]["fim_ts"], 1765043820)

        # contador do dia: 25 + 35 + 40 = 100 s -> 1.7 min
        self.assertAlmostEqual(self._ent("desenho_minutos_hoje"), 1.7, places=6)

    def test_desenho_ultima_recebe_o_fim_do_bloco(self):
        self._bloco(1765043487, 1765043512, 25)
        ultima = self._ent("desenho_ultima")
        self.assertEqual(ultima.timestamp(), 1765043512)

        self._bloco(1765043726, 1765043762, 35)
        self.assertEqual(self._ent("desenho_ultima").timestamp(), 1765043762)

        self._bloco(1765043780, 1765043820, 40)
        self.assertEqual(self._ent("desenho_ultima").timestamp(), 1765043820)

    def test_bloco_cinco_minutos_depois_cria_sessao_nova(self):
        self._bloco(1765043726, 1765043762, 35)
        uid_anterior = self._sessao()["u"]

        self.assertTrue(self._bloco(1765044120, 1765044150, 30))
        sessao = self._sessao()
        self.assertNotEqual(sessao["u"], uid_anterior)
        self.assertEqual(sessao["i"], 1765044120)
        self.assertEqual(sessao["s"], 30)
        self.assertLess(len(self._ent("desenho_sessao")), 255)

        # 2 blocos aplicados, 2 uids guardados
        self.assertEqual(len(self._ent("desenho_uids").split(",")), 2)

    def test_uid_repetido_nao_conta_duas_vezes(self):
        args = (1765043487, 1765043512, 25)
        self.assertTrue(self._bloco(*args))
        self.assertFalse(self._bloco(*args))
        self.assertAlmostEqual(self._ent("desenho_minutos_hoje"), 0.4, places=6)

    def test_bloco_invalido_e_ignorado(self):
        self.assertFalse(self._bloco(1765043487, 1765043512, 0))
        self.assertFalse(self._bloco(1765043512, 1765043487, 25))
        self.assertIsNone(self._ent("desenho_ultima"))
