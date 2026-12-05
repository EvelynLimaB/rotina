# Instalar em outra casa

O que a integração entrega sozinha: entidades, serviços e sensores.
O que é da casa: dashboard (modelo incluído) e lembretes (opcionais).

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

1. Baixe [`dashboard/rotina.yaml`](dashboard/rotina.yaml)
2. Substitua **todas** as ocorrências de `<slug>` pelo slug escolhido
3. Salve como `rotina-<slug>.yaml` na pasta de configuração
4. Registre:

```yaml
lovelace:
  dashboards:
    rotina-<slug>:
      mode: yaml
      title: Rotina
      icon: mdi:water-outline
      show_in_sidebar: true
      filename: rotina-<slug>.yaml
```

5. Reinicie o Home Assistant

O dashboard chama `rotina.agua_registrar`, `rotina.banho_encerrar` etc. —
**não** depende de nenhum script YAML.

## 3. Calendário (opcional)

Banho e estudo tentam gravar em `<slug>/realizado` no Radicale, usando
`/config/radicale.conf` e `/config/.radicale_pass`. Sem esse arquivo, a
gravação falha em silêncio e a rotina continua funcionando.

## 4. Lembretes (opcional, não incluído)

A integração **não** cria automações. Lembretes de água, banho e cabelo são
automações da casa, com o serviço de notificação do aparelho. Podem ser
adicionados depois, sem tocar na integração.
