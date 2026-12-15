"""Correcoes de robustez de `services.py`.

Cada teste aqui cobre um bug que so aparece em producao: bloco atrasado
zerando o dia, uid reservado sem evento no calendario, banho registrado sem
limpar `banho_inicio`, janela invertida no PUT e horario com data no
`input_datetime`. Reaproveita os stubs e o carregador sintetico de
`test_desenho_bloco.py`, que ja traz `services` importado.
"""

import json
import types
import unittest
from datetime import datetime, timezone

import test_desenho_bloco as _base

_svc = _base._svc
_rodar = _base._rodar
_Entidade = _base._Entidade
DOC = _base.DOC
TZ = _base.TZ

_SENTINELA = datetime(1970, 1, 1, tzinfo=timezone.utc)


# --------------------------------------------------------------- hass falso

class _Estado:
    def __init__(self, estado):
        self.state = estado


class _Estados:
    def __init__(self, dados=None):
        self._dados = dict(dados or {})

    def get(self, entity_id):
        return self._dados.get(entity_id)


class _Hass:
    """hass minimo; executa o "executor" na hora, como o HA faria."""

    def __init__(self, data=None, estados=None):
        self.data = {} if data is None else data
        self.states = _Estados(estados)

    def async_create_task(self, coro):
        coro.close()

    async def async_add_executor_job(self, funcao, *args):
        return funcao(*args)


def _call(dados):
    return types.SimpleNamespace(data=dados)


def _d_desenho(minutos=0.0, dia=None):
    return {
        "entities": {
            "desenho_minutos_hoje": _Entidade(minutos),
            "desenho_dia": _Entidade(dia),
            "desenho_ultima": _Entidade(None),
            "desenho_uids": _Entidade(""),
            "desenho_sessao": _Entidade(""),
        }
    }


# ------------------------------------------------- A. bloco atrasado

class TestSomaDesenhoAtrasada(unittest.TestCase):
    def setUp(self):
        self.hass = _Hass()
        hoje = datetime(2026, 12, 8, 0, 0, tzinfo=TZ)
        self.d = _d_desenho(minutos=42.0, dia=hoje)

    def _ent(self, chave):
        return self.d["entities"][chave].native_value

    def test_bloco_de_ontem_nao_mexe_no_contador_de_hoje(self):
        atrasado = datetime(2026, 12, 7, 22, 0, tzinfo=TZ)
        _rodar(_svc._soma_desenho(self.hass, "eve", self.d, 5.0, atrasado))

        self.assertAlmostEqual(self._ent("desenho_minutos_hoje"), 42.0, places=6)
        self.assertEqual(
            self._ent("desenho_dia"), datetime(2026, 12, 8, 0, 0, tzinfo=TZ)
        )
        self.assertIsNone(self._ent("desenho_ultima"))

    def test_bloco_do_mesmo_dia_continua_somando(self):
        agora = datetime(2026, 12, 8, 10, 0, tzinfo=TZ)
        _rodar(_svc._soma_desenho(self.hass, "eve", self.d, 5.0, agora))
        self.assertAlmostEqual(self._ent("desenho_minutos_hoje"), 47.0, places=6)


# ------------------------------------------------- B. uid sem evento

class TestAplicarBlocoFalhaNoPut(unittest.TestCase):
    def setUp(self):
        self.hass = _Hass()
        self.d = _d_desenho()

    def _ent(self, chave):
        return self.d["entities"][chave].native_value

    def test_falha_libera_o_uid_e_aceita_o_retry(self):
        inicio, fim, segundos = 1765043487, 1765043512, 25

        async def _cenario():
            original = _svc._put_evento

            def _falha(*args, **kwargs):
                raise OSError("Radicale fora do ar")

            def _ok(*args, **kwargs):
                return "HTTP 201"

            _svc._put_evento = _falha
            try:
                primeira = await _svc._aplicar_bloco(
                    self.hass, "eve", self.d, DOC, inicio, fim, segundos, "bloco-1"
                )
            finally:
                _svc._put_evento = original

            depois_da_falha = {
                "uids": self._ent("desenho_uids"),
                "minutos": self._ent("desenho_minutos_hoje"),
                "sessao": self._ent("desenho_sessao"),
            }

            _svc._put_evento = _ok
            try:
                segunda = await _svc._aplicar_bloco(
                    self.hass, "eve", self.d, DOC, inicio, fim, segundos, "bloco-1"
                )
            finally:
                _svc._put_evento = original
            return primeira, depois_da_falha, segunda

        with self.assertLogs(_svc._LOGGER, level="WARNING") as captura:
            primeira, depois, segunda = _rodar(_cenario())

        avisos = [linha for linha in captura.output if "nao gravado" in linha]
        self.assertEqual(len(avisos), 1, captura.output)
        self.assertIn("bloco-1", avisos[0])
        self.assertIn("Radicale fora do ar", avisos[0])

        self.assertFalse(primeira, "bloco recusado quando o evento nao existe")
        self.assertEqual(depois["uids"], "", "uid reservado nao pode ficar na lista")
        self.assertAlmostEqual(depois["minutos"], 0.0, places=6)
        self.assertEqual(depois["sessao"], "")

        self.assertTrue(segunda, "retry com o mesmo uid precisa ser aceito")
        self.assertIn("bloco-1", self._ent("desenho_uids").split(","))
        self.assertAlmostEqual(self._ent("desenho_minutos_hoje"), 0.4, places=6)
        self.assertEqual(json.loads(self._ent("desenho_sessao"))["s"], 25)


# ------------------------------------------------- C. banho_inicio limpo

class TestBanhoRegistrarLimpaInicio(unittest.TestCase):
    def setUp(self):
        self.d = {
            "entities": {
                "banho_inicio": _Entidade(_SENTINELA),
                "ultimo_banho": _Entidade(None),
                "duracao_banho": _Entidade(12.0),
                "ultimo_evento_banho": _Entidade(""),
                "ultimo_cabelo": _Entidade(None),
            }
        }
        self.hass = _Hass(
            data={
                _svc.DOMAIN: {
                    "by_slug": {"eve": "e1"},
                    "entries": {"e1": self.d},
                }
            }
        )
        self.espelhos = []
        self._original = _svc._espelhar

        async def _espelhar_falso(hass, slug, resumo, dur, uid=None,
                                  inicio_ts=None, fim_ts=None, aguardar=False):
            self.espelhos.append({"resumo": resumo, "uid": uid, "aguardar": aguardar})

        _svc._espelhar = _espelhar_falso
        self.addCleanup(setattr, _svc, "_espelhar", self._original)

    def _ent(self, chave):
        return self.d["entities"][chave].native_value

    def test_registrar_deixa_a_sentinela_e_encerrar_nao_cria_evento(self):
        call = _call({"pessoa": "eve"})
        _rodar(_svc._banho_registrar(self.hass, call))

        self.assertEqual(self._ent("banho_inicio"), _SENTINELA)
        self.assertEqual(len(self.espelhos), 1)

        _rodar(_svc._banho_encerrar(self.hass, call))

        self.assertEqual(len(self.espelhos), 1, "encerrar nao pode fabricar outro evento")
        self.assertEqual(self._ent("banho_inicio"), _SENTINELA)


# ------------------------------------------------- E. janela invertida

class TestPutEventoJanela(unittest.TestCase):
    def test_fim_antes_do_inicio_nao_grava(self):
        with self.assertLogs(_svc._LOGGER, level="WARNING") as captura:
            status = _svc._put_evento("eve", "Banho", 10, "uid-invertido", 2000.0, 1000.0)

        self.assertEqual(status, "")
        avisos = [linha for linha in captura.output if "invertida" in linha]
        self.assertEqual(len(avisos), 1, captura.output)
        self.assertIn("uid-invertido", avisos[0])


# ------------------------------------------------- F. _hora com data

class TestHoraComData(unittest.TestCase):
    def test_data_e_hora_devolve_hora_e_minuto(self):
        hass = _Hass(estados={"input_datetime.eve_inicio_dia": _Estado("2026-12-08 06:30:00")})
        self.assertEqual(_svc._hora(hass, "eve", "inicio_dia", (4, 0)), (6, 30))

    def test_hora_invalida_cai_no_padrao_e_avisa(self):
        hass = _Hass(estados={"input_datetime.eve_inicio_dia": _Estado("abacaxi")})
        with self.assertLogs(_svc._LOGGER, level="WARNING"):
            self.assertEqual(_svc._hora(hass, "eve", "inicio_dia", (4, 0)), (4, 0))


if __name__ == "__main__":
    unittest.main()
