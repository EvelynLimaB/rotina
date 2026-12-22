# Rotina — integração para Home Assistant

![Validate](https://github.com/EvelynLimaB/rotina/actions/workflows/validate.yml/badge.svg)
![Tests](https://github.com/EvelynLimaB/rotina/actions/workflows/tests.yml/badge.svg)

Cria as entidades de **uma pessoa** a partir de uma config entry. O slug vira
prefixo dos `entity_id`: `number.<slug>_agua_hoje`, `datetime.<slug>_ultima_agua`,
`text.<slug>_estudo_area_ativa`, `select.<slug>_estudo_area`,
`sensor.<slug>_estudo_relatorio`.

## O que já funciona

- um perfil = uma config entry (slug, nome, áreas de estudo);
- entidades criadas em runtime, sem YAML e sem restart;
- restauração de estado após restart (`RestoreEntity`);
- serviços de domínio:
  - `rotina.agua_registrar` / `rotina.agua_desfazer`
  - `rotina.dente_escovar` / `rotina.dente_desfazer`
  - `rotina.banho_iniciar` / `rotina.banho_encerrar` / `rotina.banho_registrar`
  - `rotina.banho_descartar` (fecha banho aberto sem gravar evento)
  - `rotina.cabelo_registrar`
  - `rotina.estudo_registrar` / `rotina.estudo_encerrar`
- options flow: editar as áreas (adicionar cria entidades, remover apaga do
  registry) sem recriar a entry;
- sensores derivados: litros, meta com calor, corrente, recorde, folgas,
  recuperação, totais de estudo e relatório;
- escrita no Radicale em `<slug>/realizado`, com falha silenciosa
  (calendário fora do ar não derruba a rotina);
- **dashboard gerado** a partir das entries: cada pessoa recebe o próprio bloco,
  com as áreas de estudo dela. Criar a entry e reiniciar basta — não se edita
  YAML, e o painel é registrado na barra lateral pela integração.
- **pacote gerado** (`packages/rotina.yaml`): `input_datetime` por pessoa,
  lembretes de água/banho/cabelo/escovação no aparelho escolhido e um único
  tratador dos botões da notificação. Sem aparelho configurado (ou com o
  aparelho em **Desligado**), nenhuma automação é gerada; sem escolha explícita,
  o `notify` é resolvido sozinho pelo único `mobile_app_<slug>_*` do usuário.
  Sem `homeassistant.packages` no `configuration.yaml`, a integração acrescenta
  a linha sozinha (com backup e validação do YAML) e reinicia o HA uma vez para
  ativar; se não conseguir, mostra o reparo `packages_ausente`.
- **aparelho escolhido na mão**: config e opções listam **Automático**,
  **Desligado** e os serviços `notify.*` (aparelhos do app aparecem como
  "App Home Assistant: <aparelho>"). Quem fica sem aparelho resolvido e não
  escolheu Desligado aparece no reparo `sem_notificacao`.
- ambos os arquivos começam com um marcador; um arquivo sem o marcador é tratado
  como edição manual e **não** é sobrescrito.

## O que falta

- testes de integração com HA (`pytest-homeassistant-custom-component`) — a
  lógica pura já tem 26 testes;
- empacotamento HACS: publicado em https://github.com/EvelynLimaB/rotina
  (validação HACS + hassfest verde).

## Instalação manual (desenvolvimento)

```
custom_components/rotina -> /config/custom_components/rotina
reiniciar o HA
Configurações -> Dispositivos e serviços -> Adicionar integração -> Rotina
```

Para outra casa, siga [INSTALAR.md](INSTALAR.md) — HACS e a entry. O resto é
gerado (a linha de `packages:` é acrescentada pela própria integração).

## Leitor do ledger (`analysis/ledger.py`)

Lê `<slug>/realizado` no CalDAV (ou uma pasta de `.ics`) e resume por semana
ISO: sessões e minutos por domínio, série de estudo e percentis p50/p60/p90.

```bash
python3 analysis/ledger.py --base http://100.81.206.22:5232 --user eve \
  --password-file /config/.radicale_pass --slug eve --slug ellie --semanas 8

python3 analysis/ledger.py --dir ./ics --json
```

**Por que a janela inclui semanas vazias:** percentil calculado só sobre
semanas que tiveram evento exagera a mediana — o mês em que você não estudou
desaparece da conta. `--semanas N` monta a série completa, com zero nas
semanas sem registro, e separa `semanas_com_estudo`.

## Testes

```bash
pytest -q                                  # suite completa (151)
```

- **12** novos em `tests/test_rotina_v025.py`: `packages_config` (inserção no
  `configuration.yaml`, backup, validação, casos em que não mexe), opções de
  aparelho (Automático / Desligado / rótulo amigável), fluxo salvando
  `Desligado` sem gerar `notify.-`, reparo `sem_notificacao` e agendamento do
  reinício automático.
- **17** de lógica pura: dia lógico, água, minutos, corrente com folga, áreas.
- **8** do leitor: parse de iCalendar, linha continuada, semana, janela vazia.
- **14** de política: percentil, teto/piso, escalonamento gradual, as três
  políticas de retomada (antiga, nova, exclui) e contagem de falha.
- **18** do dashboard: bloco por pessoa, áreas do próprio perfil, helper de
  banho opcional, visibilidade por usuário, escolha entre `script.*` e
  `rotina.*`, YAML válido e preservação de arquivo editado à mão.
- **12** do pacote: helpers sempre, lembretes só com aparelho, ids por pessoa,
  tratador único, janela que atravessa a meia-noite.
- **10** de integração com Home Assistant (`tests/ha_integration.py`, pytest
  + `pytest-homeassistant-custom-component`): entry, entidades, serviços, água,
  dente, estudo, área inválida, pessoa inexistente, options flow e remoção.

O CI roda toda a suíte (`pytest -q`) em cada push (`.github/workflows/tests.yml`).

**Lacuna conhecida:** o harness `pytest-homeassistant-custom-component` está pinado
em `0.13.357`, que corresponde ao HA **2026.8.3** — a última release do pacote.
A instância de produção roda **2026.12.0** e é validada por smoke test manual
(serviços, água, banho, estudo, dashboard). Quando o pacote publicar um pin para
2026.12.x, atualizamos `requirements_test.txt` e rodamos a suíte de novo.

O `custom_components` do `/config` está fora do git do HA; o código-fonte vive
neste repositório e é copiado por `scp`.
