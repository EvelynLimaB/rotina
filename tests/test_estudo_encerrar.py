"""`estudo_encerrar` precisa matar o carimbo de inicio junto com a sessao.

Antes ele limpava `estudo_area_ativa` e deixava `estudo_inicio` apontando para o
comeco da ultima sessao. O cartao decide o banner por `estudo_inicio` (qualquer
valor diferente de 1970), entao toda sessao encerrada continuava aparecendo como
"Estudo aberto desde ...".

Reaproveita o hass falso e o carregador sintetico de `test_banho_registrar.py`,
que por sua vez reusa `test_desenho_bloco.py`.
"""

import types
import unittest
from datetime import timedelta

import test_banho_registrar as _b

_svc = _b._svc
_rodar = _b._rodar
TZ = _b.TZ
FIXO = _b.FIXO


class TestEstudoEncerrar(unittest.TestCase):
    def setUp(self):
        self.entidades = _b._entidades(
            estudo_area_ativa="rust",
            estudo_inicio=FIXO - timedelta(minutes=30),
            estudo_area_rust_minutos=0.0,
            estudo_area_rust_semana=0.0,
            estudo_area_rust_anterior=0.0,
            estudo_area_rust_total=0.0,
            estudo_area_rust_ultima=None,
            estudo_minutos_semana=0.0,
            estudo_semana_ref=None,
        )
        self.hass = _b._Hass(self.entidades)
        self.eventos = []

        self._put_original = _svc._put_evento

        def _put_falso(slug, resumo, dur, uid, inicio_ts, fim_ts):
            self.eventos.append({"slug": slug, "resumo": resumo, "dur": dur})
            return "HTTP 201"

        _svc._put_evento = _put_falso
        self.addCleanup(setattr, _svc, "_put_evento", self._put_original)

        self._now_original = _svc.dt_util.now
        _svc.dt_util.now = lambda: FIXO
        self.addCleanup(setattr, _svc.dt_util, "now", self._now_original)

    def _chamar(self, handler, **dados):
        dados.setdefault("pessoa", "eve")

        async def _disparar():
            await handler(self.hass, types.SimpleNamespace(data=dados))
            await self.hass.async_block_till_done()

        return _rodar(_disparar())

    def test_encerrar_zera_o_carimbo_e_soma_os_minutos(self):
        self._chamar(_svc._estudo_encerrar)

        self.assertEqual(self.entidades["estudo_inicio"].native_value, _svc.MARCA_VAZIA)
        self.assertEqual(self.entidades["estudo_area_ativa"].native_value, "")
        self.assertEqual(self.entidades["estudo_area_rust_minutos"].native_value, 30.0)
        self.assertEqual(self.entidades["estudo_minutos_semana"].native_value, 30.0)
        self.assertEqual(len(self.eventos), 1)
        self.assertEqual(self.eventos[0]["resumo"], "Estudo - rust")
        self.assertEqual(self.eventos[0]["dur"], 30)

    def test_encerrar_sem_sessao_nao_toca_no_carimbo_vazio(self):
        self.entidades["estudo_area_ativa"].native_value = ""
        self.entidades["estudo_inicio"].native_value = _svc.MARCA_VAZIA

        self._chamar(_svc._estudo_encerrar)

        self.assertEqual(self.entidades["estudo_inicio"].native_value, _svc.MARCA_VAZIA)
        self.assertEqual(self.eventos, [])

    def test_registrar_de_novo_apos_encerrar_abre_carimbo_novo(self):
        self._chamar(_svc._estudo_encerrar)
        self._chamar(_svc._estudo_registrar, area="rust")

        self.assertEqual(self.entidades["estudo_inicio"].native_value, FIXO)
        self.assertEqual(self.entidades["estudo_area_ativa"].native_value, "rust")

    def test_sessao_que_atravessa_a_semana_conta_na_semana_em_que_fechou(self):
        # A sessao comecou na semana anterior (ref = sabado 05/12) e fechou
        # segunda 07/12 (FIXO). Antes, os minutos iam para o contador da semana
        # velha e eram zerados no proximo registro.
        self.entidades["estudo_semana_ref"].native_value = FIXO - timedelta(days=2)
        self.entidades["estudo_area_rust_semana"].native_value = 3.0
        self.entidades["estudo_area_rust_anterior"].native_value = 0.0
        self.entidades["estudo_minutos_semana"].native_value = 120.0

        self._chamar(_svc._estudo_encerrar)

        # total por area continua acumulando os 30 min medidos
        self.assertEqual(self.entidades["estudo_area_rust_minutos"].native_value, 30.0)
        # das 3 sessoes da semana velha, 1 era esta sessao: anterior = 2;
        # a semana nova comeca com 1 sessao e os 30 min (nao herda os 120)
        self.assertEqual(self.entidades["estudo_area_rust_anterior"].native_value, 2.0)
        self.assertEqual(self.entidades["estudo_area_rust_semana"].native_value, 1.0)
        self.assertEqual(self.entidades["estudo_minutos_semana"].native_value, 30.0)
        self.assertEqual(self.entidades["estudo_semana_ref"].native_value, FIXO)
        self.assertEqual(len(self.eventos), 1)
        self.assertEqual(self.eventos[0]["dur"], 30)


if __name__ == "__main__":
    unittest.main()
