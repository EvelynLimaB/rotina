# Rotina — integração para Home Assistant

Cria as entidades de **uma pessoa** a partir de uma config entry. O slug vira
prefixo dos `entity_id`: `number.<slug>_agua_hoje`, `datetime.<slug>_ultima_agua`,
`text.<slug>_estudo_area_ativa`, `select.<slug>_estudo_area`.

## Estado

MVP funcional. Plataformas: `number`, `datetime`, `text`, `select`.

Já faz:

- um perfil = uma config entry;
- entidades criadas em runtime, sem YAML e sem restart;
- áreas de estudo configuráveis na entry (`livre,rust`);
- remover a entry remove as entidades.

Ainda não faz:

- sensores derivados (litros, meta com calor, relatório, corrente);
- ações de domínio (registrar água, iniciar/encerrar banho, sessão de estudo);
- options flow (editar áreas/nome sem recriar);
- testes e empacotamento HACS.

## Instalação manual (desenvolvimento)

```
custom_components/rotina -> /config/custom_components/rotina
reiniciar o HA
Configurações -> Dispositivos e serviços -> Adicionar integração -> Rotina
```

O `custom_components` do `/config` está fora do git do HA; o código-fonte vive
neste repositório e é copiado por `scp`.
