# Instalar em outra casa

A integração entrega tudo que é derivável: entidades, serviços, sensores, o painel
e os lembretes.

## 1. Integração

1. HACS → três pontos → **Custom repositories**
2. `https://github.com/EvelynLimaB/rotina`, categoria **Integration**
3. Instalar e reiniciar o Home Assistant
4. Configurações → Dispositivos e serviços → **Adicionar integração** → **Rotina**
5. Preencher:
   - **slug**: prefixo dos entity_ids (ex: `maria`)
   - **nome**: como aparece na interface
   - **áreas**: separadas por vírgula (ex: `livre,estudo`)
   - **usuário do HA**: quem vê o bloco no painel (pode ficar vazio)
   - **aparelho**: serviço `notify.*` para os lembretes (pode ficar vazio)

## 2. Pacotes (uma linha, uma vez)

Só isso é manual, e é limitação do Home Assistant: `packages` só existe no
`configuration.yaml`.

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Crie a pasta `packages/` dentro de `/config` se ela não existir. Sem essa linha os
helpers e lembretes gerados não carregam — a integração avisa no log.

## 3. O que a integração gera

| Arquivo | Conteúdo |
|---|---|
| `rotina-dashboard.yaml` | painel **Rotina**, um bloco por pessoa, com as áreas dela |
| `packages/rotina.yaml` | `input_datetime` por pessoa, lembretes (se houver aparelho) e o tratador dos botões da notificação |

Os dois começam com `# gerado por rotina - nao editar a mao`. Arquivo **sem** esse
marcador é tratado como edição manual e não é sobrescrito.

O painel é registrado na barra lateral pela própria integração — **não** precisa de
bloco `lovelace:` no `configuration.yaml`.

Reinicie depois de criar uma pessoa: os pacotes e as automações são lidos no boot.

## 4. Lembretes

Só existem para quem tem **aparelho** configurado. A janela de horas é
`input_number.rotina_aviso_inicio` e `input_number.rotina_aviso_fim` (padrão 8 e
22; valores `11` e `1` significam 11:00 até 00:59). Ajuste na interface.

Os botões da notificação (`Bebi`, `Tomei banho`, `Banho + cabelo`, `Já lavei`)
chamam `rotina.*` — ou `script.*`, se a casa tiver esses scripts.

## 5. Calendário (opcional)

Banho, estudo e desenho tentam gravar em `<slug>/realizado` no Radicale, lendo
`/config/radicale.conf`:

```ini
base=http://SEU_SERVIDOR:5232
user=SEU_USUARIO
passfile=/config/.radicale_pass
```

O `passfile` contém a senha do Radicale (só para a integração; o arquivo não é
lido pelo HA). Sem `/config/radicale.conf` ou faltando algum desses campos, a
gravação é ignorada em silêncio e a rotina continua funcionando normalmente.

## 5b. Avisos automáticos

- Sem `notify` escolhido, a integração usa o único `mobile_app_<slug>_*` que
  existir (ex.: `mobile_app_maria_cel`). Sem `user_id`, casa pelo nome do
  usuário do HA. Se não houver candidato único, escolha manualmente nas opções.
- Se `packages:` não estiver no `configuration.yaml`, os helpers não carregam e
  o HA mostra um **reparo** (Configurações → Reparos) com o trecho a adicionar.
- O celular precisa estar com o app Companion registrado para o `notify`
  existir; se o app for instalado depois da entry, reinicie o HA (ou recarregue
  a integração) para os lembretes serem gerados.

## 6. O que continua manual, e por quê

| Passo | Motivo |
|---|---|
| Instalar pelo HACS | é o próprio HACS |
| Criar a pessoa na integração | é a ação, não burocracia |
| A linha de `packages:` | o HA só aceita includes no `configuration.yaml` |
| Instalar e logar o app no celular | é o aparelho de cada pessoa |
| Reiniciar depois de criar pessoa | YAML e automações são lidos no boot |
