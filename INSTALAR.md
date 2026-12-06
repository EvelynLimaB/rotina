# Instalar em outra casa

O que a integração entrega sozinha: entidades, serviços, sensores e o dashboard.
O que é da casa: lembretes (opcionais).

## 1. Integração

1. HACS → três pontos → **Custom repositories**
2. `https://github.com/EvelynLimaB/rotina`, categoria **Integration**
3. Instalar e reiniciar o Home Assistant
4. Configurações → Dispositivos e serviços → **Adicionar integração** → **Rotina**
5. Preencher:
   - **slug**: prefixo dos entity_ids (ex: `maria`)
   - **nome**: como aparece na interface
   - **áreas**: separadas por vírgula (ex: `livre,estudo`)

Pronto: existem `number.maria_agua_hoje`, `sensor.maria_estudo_relatorio`,
`select.maria_estudo_area` e os serviços `rotina.*`.

## 2. Dashboard

A integração **gera** `/config/rotina-dashboard.yaml` no primeiro start, com um
bloco por pessoa e as áreas de estudo de cada uma. Você não edita YAML.

1. Registre o dashboard uma única vez:

```yaml
lovelace:
  dashboards:
    rotina:
      mode: yaml
      title: Rotina
      icon: mdi:water-outline
      show_in_sidebar: true
      filename: rotina-dashboard.yaml
```

2. Reinicie o Home Assistant.

**Outra pessoa depois?** Configurações → Dispositivos e serviços → Rotina →
adicionar integração. O bloco dela entra no dashboard no próximo restart.

O arquivo começa com `# gerado por rotina - nao editar a mao`. Se você já tem um
dashboard próprio **sem** esse marcador, ele é tratado como edição manual e a
integração não toca nele.

O dashboard chama `rotina.agua_registrar`, `rotina.banho_encerrar` etc. — **não**
depende de nenhum script YAML. Se a casa tiver `script.agua_registrar` e os
demais, os botões usam o script (a lógica local) em vez do serviço.

## 3. Calendário (opcional)

Banho e estudo tentam gravar em `<slug>/realizado` no Radicale, usando
`/config/radicale.conf` e `/config/.radicale_pass`. Sem esse arquivo, a
gravação falha em silêncio e a rotina continua funcionando.

## 4. Lembretes (opcional, mas recomendado)

O kit traz dois arquivos em [`kit/`](kit/):

| Arquivo | O que é |
|---|---|
| `helpers.yaml` | dois `input_datetime` que a integração **não** cria: `inicio_dia` (fronteira do dia lógico) e `hora_banho` (horário do lembrete) |
| `avisos.yaml` | lembretes de água, banho e cabelo + o tratador dos botões da notificação |

Passos:

1. Instale o add-on **File Editor** (ou Samba).
2. Crie a pasta `packages/` dentro do `/config`.
3. Copie os dois arquivos para lá e **substitua**:
   - `<slug>` pelo seu slug (ex: `maria`)
   - `<dispositivo>` pelo serviço de notificação (ex: `mobile_app_maria`)
4. No `configuration.yaml`, adicione:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

5. Reinicie o Home Assistant.
6. Ajuste o horário do banho em `input_datetime.<slug>_hora_banho` (padrão 21:00).
   A janela dos lembretes de água é 08h–22h e está no próprio `avisos.yaml`.

O serviço de notificação aparece em **Configurações → Dispositivos e serviços →
Aplicativo móvel → entidade `notify.*`**. Sem o app instalado no celular, não há
para onde notificar.
