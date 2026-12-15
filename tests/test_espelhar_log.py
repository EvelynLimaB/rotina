"""Falha de calendario em `_espelhar` precisa virar warning, nao silencio.

`_espelhar` agenda uma task e grava o evento em segundo plano: uma excecao ali
nao pode derrubar o servico, mas tambem nao pode sumir. O teste forca o PUT a
falhar e exige o warning com uid e resumo; sem o `_LOGGER.warning` a mensagem
nunca sai e `assertLogs` falha.

Reaproveita os stubs de `homeassistant`/`voluptuous` e o carregador sintetico
do pacote de `test_desenho_bloco.py`, que ja traz `services` importado.
"""

import asyncio
import unittest

import test_desenho_bloco as _base

_svc = _base._svc
_rodar = _base._rodar


class _HassComLoop:
    """hass falso que executa de verdade as tasks criadas, como o HA faz."""

    def __init__(self):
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


class TestEspelharFalha(unittest.TestCase):
    def test_falha_no_calendario_loga_uid_e_resumo(self):
        hass = _HassComLoop()
        uid = "rotina-teste-20261207120000-abcdef@eve"
        resumo = "Estudo Rust"

        def _put_que_falha(*args, **kwargs):
            raise OSError("Radicale fora do ar")

        original = _svc._put_evento
        _svc._put_evento = _put_que_falha
        self.addCleanup(setattr, _svc, "_put_evento", original)

        async def _disparar():
            # nao levanta: a excecao do executor morre dentro da task
            await _svc._espelhar(hass, "eve", resumo, 15, uid=uid)
            await hass.async_block_till_done()

        with self.assertLogs(_svc._LOGGER, level="WARNING") as captura:
            _rodar(_disparar())

        avisos = [linha for linha in captura.output if "nao gravado" in linha]
        self.assertEqual(len(avisos), 1, captura.output)
        self.assertIn(uid, avisos[0])
        self.assertIn(resumo, avisos[0])
        self.assertIn("Radicale fora do ar", avisos[0])


if __name__ == "__main__":
    unittest.main()
