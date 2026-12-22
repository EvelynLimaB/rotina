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

## 2. Pacotes (automático)

A integração gera `/config/packages/rotina.yaml`, mas o Home Assistant só lê a
pasta `packages/` se o `configuration.yaml` tiver:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Num Home Assistant novo essa linha não existe. A integração acrescenta sozinha
(com backup em `/config/backups/<data>-pre-rotina-packages/configuration.yaml`
e validação do YAML), avisa numa notificação e reinicia o Home Assistant em 5
segundos para ativar os helpers e lembretes. Se o `configuration.yaml` estiver
num formato que ela não mexe com segurança (ex.: `homeassistant: !include ...`),
ela não altera nada e mostra o **reparo** com o trecho para adicionar à mão.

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

Só existem para quem tem **aparelho** configurado. No campo **aparelho** dá para
escolher **Automático** (detecta o `mobile_app_<slug>_*` pelo slug do perfil),
**Desligado (sem lembretes)** ou um aparelho da lista (os do app aparecem como
"App Home Assistant: <aparelho>"). A janela de horas é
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
- Quem está sem aparelho resolvido e não escolheu **Desligado** aparece no
  **reparo** `sem_notificacao` (Configurações → Reparos); o reparo some sozinho
  quando o app registra o aparelho ou quando você escolhe na lista.
- Se `packages:` não estiver no `configuration.yaml`, a integração acrescenta
  (backup + reinício automático); se não conseguir editar com segurança, mostra
  o **reparo** `packages_ausente` com o trecho para adicionar à mão.
- O celular precisa estar com o app Companion registrado para o `notify`
  existir; se o app for instalado depois da entry, a integração refaz o pacote
  e as automações sozinha quando o serviço `mobile_app_*` aparece.

## 6. O que continua manual, e por quê

| Passo | Motivo |
|---|---|
| Instalar pelo HACS | é o próprio HACS |
| Criar a pessoa na integração | é a ação, não burocracia |
| Instalar e logar o app no celular | é o aparelho de cada pessoa |
| Reiniciar depois de criar pessoa | YAML e automações são lidos no boot |
