"""`banho_registrar` precisa ser recuperavel: uid derivado do fim, duracao
explicita com clamp e uid persistido em `text.<slug>_ultimo_evento_banho`.

Antes o servico gerava `uuid4` dentro de `_put_evento` e ninguem guardava o
uid, entao um evento perdido nao podia ser refeito. Estes testes fixam
`dt_util.now()`, capturam o `_put_evento` (mantendo `_espelhar` real) e olham
os argumentos que chegam ao calendario.

Reaproveita os stubs e o carregador sintetico de `test_desenho_bloco.py`.
"""

import asyncio
import types
import unittest
from datetime import datetime, timedelta, timezone

import test_desenho_bloco as _base

_svc = _base._svc
_rodar = _base._rodar
TZ = _base.TZ

FIXO = datetime(2026, 12, 7, 21, 30, 15, tzinfo=TZ)


class _Hass:
    """hass falso com `data` de verdade e tasks executadas de verdade."""

    def __init__(self, entidades):
        self.data = {
            _svc.DOMAIN: {
                "by_slug": {"eve": "entrada-eve"},
                "entries": {"entrada-eve": {"entities": entidades}},
            }
        }
        self.tarefas = []

    def async_create_task(self, coro):
        tarefa = asyncio.get_running_loop().create_task(coro)
        self.tarefas.append(tarefa)
        return tarefa

    async def async_add_executor_job(self, funcao, *args):
        return funcao(*args)

    async def async_block_till_done(self):
        while self.tarefas:
            pendentes, self.tarefas = self.tarefas, []
            await asyncio.gather(*pendentes)


def _entidades(**valores):
    return {
        chave: _base._Entidade(valor)
        for chave, valor in valores.items()
    }


class _BaseBanho(unittest.TestCase):
    def setUp(self):
        self.entidades = _entidades(
            ultimo_banho=None,
            duracao_banho=0.0,
            ultimo_evento_banho="",
            banho_inicio=None,
            ultimo_cabelo=None,
        )
        self.hass = _Hass(self.entidades)
        self.eventos = []

        self._put_original = _svc._put_evento

        def _put_falso(slug, resumo, dur, uid, inicio_ts, fim_ts):
            self.eventos.append(
                {
                    "slug": slug,
                    "resumo": resumo,
                    "dur": dur,
                    "uid": uid,
                    "inicio_ts": inicio_ts,
                    "fim_ts": fim_ts,
                }
            )
            return "HTTP 201"

        _svc._put_evento = _put_falso
        self.addCleanup(setattr, _svc, "_put_evento", self._put_original)

        self._now_original = _svc.dt_util.now
        _svc.dt_util.now = lambda: FIXO
        self.addCleanup(setattr, _svc.dt_util, "now", self._now_original)

    # -- atalhos -------------------------------------------------------
    def _valor(self, chave):
        return self.entidades[chave].native_value

    def _chamar(self, handler, **dados):
        dados.setdefault("pessoa", "eve")
        return _rodar(self._disparar(handler, dados))

    async def _disparar(self, handler, dados):
        await handler(self.hass, types.SimpleNamespace(data=dados))
        await self.hass.async_block_till_done()

    # -- testes --------------------------------------------------------
    def test_minutos_explicitos_vira_evento_com_uid_do_fim(self):
        self._chamar(_svc._banho_registrar, minutos=12)

        self.assertEqual(len(self.eventos), 1)
        evento = self.eventos[0]
        self.assertEqual(evento["resumo"], "Banho")
        self.assertEqual(evento["dur"], 12)

        uid = evento["uid"]
        self.assertRegex(uid, r"^rotina-banho-\d{14}@eve$")
        self.assertEqual(uid, "rotina-banho-%s@eve" % FIXO.strftime("%Y%m%d%H%M%S"))

        # DTSTART = fim - 12 min; DTEND = agora
        self.assertEqual(evento["fim_ts"], FIXO.timestamp())
        self.assertEqual(
            datetime.fromtimestamp(evento["inicio_ts"], timezone.utc),
            FIXO - timedelta(minutes=12),
        )

        self.assertEqual(self._valor("ultimo_evento_banho"), uid)
        self.assertEqual(self._valor("duracao_banho"), 12.0)
        self.assertEqual(self._valor("ultimo_banho"), FIXO)

    def test_sem_minutos_e_sem_duracao_usa_25(self):
        self._chamar(_svc._banho_registrar)

        self.assertEqual(self.eventos[0]["dur"], 25)
        self.assertEqual(self._valor("duracao_banho"), 25.0)

    def test_sem_minutos_nao_herda_a_ultima_duracao(self):
        # 18 min medidos uma vez nao podem virar o padrao do botao "Tomei banho";
        # foi assim que um encerramento esquecido de 124 min se espalhou.
        self.entidades["duracao_banho"].native_value = 18.0
        self._chamar(_svc._banho_registrar)

        self.assertEqual(self.eventos[0]["dur"], 25)
        self.assertEqual(
            self.eventos[0]["inicio_ts"],
            FIXO.timestamp() - 25 * 60,
        )

    def test_minutos_fora_da_faixa_e_limitado(self):
        self._chamar(_svc._banho_registrar, minutos=999)
        self.assertEqual(self.eventos[0]["dur"], 180)
        self.assertEqual(self._valor("duracao_banho"), 180.0)
        self.assertEqual(
            self.eventos[0]["inicio_ts"], FIXO.timestamp() - 180 * 60
        )

        self.eventos.clear()
        self._chamar(_svc._banho_registrar, minutos=0)
        self.assertEqual(self.eventos[0]["dur"], 1)
        self.assertEqual(self._valor("duracao_banho"), 1.0)

    def test_mesmo_instante_gera_o_mesmo_uid(self):
        self._chamar(_svc._banho_registrar, minutos=12)
        self._chamar(_svc._banho_registrar, minutos=12)

        self.assertEqual(len(self.eventos), 2)
        self.assertEqual(self.eventos[0]["uid"], self.eventos[1]["uid"])
        self.assertEqual(self.eventos[0]["inicio_ts"], self.eventos[1]["inicio_ts"])
        self.assertEqual(self.eventos[0]["fim_ts"], self.eventos[1]["fim_ts"])

    def test_encerrar_longo_descarta_sem_inventar_evento(self):
        # banho esquecido ha 4h: o fim real e desconhecido; gravar 25 min
        # terminando agora poria o evento horas depois do banho. Descarta.
        self.entidades["banho_inicio"].native_value = FIXO - timedelta(hours=4)
        self.entidades["duracao_banho"].native_value = 18.0

        self._chamar(_svc._banho_encerrar)

        self.assertEqual(self.eventos, [])
        self.assertEqual(self._valor("ultimo_evento_banho"), "")
        self.assertEqual(self._valor("duracao_banho"), 18.0)
        self.assertEqual(
            self._valor("banho_inicio"),
            datetime(1970, 1, 1, tzinfo=timezone.utc),
        )


class TestSchemaBanho(unittest.TestCase):
    def test_banho_registrar_aceita_minutos(self):
        registros = {}

        class _Servicos:
            def async_register(self, dominio, nome, handler, schema=None):
                registros[nome] = schema

        hass = types.SimpleNamespace(services=_Servicos(), data={})
        _rodar(_svc.async_setup_services(hass))

        schema = registros["banho_registrar"]
        validado = schema({"pessoa": "eve", "minutos": 12})
        self.assertEqual(validado["pessoa"], "eve")
        self.assertEqual(validado["minutos"], 12)

        # no stub de voluptuous da suite os campos ficam visiveis
        campos = getattr(schema, "campos", None)
        if campos is not None:
            nomes = {getattr(chave, "nome", chave) for chave in campos}
            self.assertIn("minutos", nomes)


if __name__ == "__main__":
    unittest.main()
