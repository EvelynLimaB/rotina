# Rotina — integração para Home Assistant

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
  - `rotina.cabelo_registrar`
  - `rotina.estudo_registrar` / `rotina.estudo_encerrar`
- options flow: editar as áreas (adicionar cria entidades, remover apaga do
  registry) sem recriar a entry;
- sensores derivados: litros, meta com calor, corrente, recorde, folgas,
  recuperação, totais de estudo e relatório;
- escrita no Radicale em `<slug>/realizado`, com falha silenciosa
  (calendário fora do ar não derruba a rotina).

## O que falta

- testes automatizados e empacotamento HACS (`hacs.json`, release, validação).

## Instalação manual (desenvolvimento)

```
custom_components/rotina -> /config/custom_components/rotina
reiniciar o HA
Configurações -> Dispositivos e serviços -> Adicionar integração -> Rotina
```

Para outra casa, siga [INSTALAR.md](INSTALAR.md) — HACS + dashboard, sem YAML
de lógica.

O `custom_components` do `/config` está fora do git do HA; o código-fonte vive
neste repositório e é copiado por `scp`.
