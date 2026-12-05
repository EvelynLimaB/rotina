# Publicar no GitHub (HACS)

O código está pronto para ser um repositório HACS. Publicar exige a **sua**
conta — não é algo que se faça sem escolher dono, nome e visibilidade.

## 1. Criar o repositório

```bash
cd rotina-integracao
gh repo create rotina --public --source=. --push \
  --description "Rotina pessoal no Home Assistant: um perfil por config entry"
```

Sem `gh`: criar o repositório vazio no site e depois

```bash
git remote add origin git@github.com:<usuario>/rotina.git
git push -u origin main --tags
```

## 2. Tópicos (a validação do HACS exige)

No GitHub: Settings → Topics → adicionar `home-assistant` e `hacs`.

## 3. Release

```bash
git tag -a v0.1.0 -m "primeira versao"
git push origin v0.1.0
gh release create v0.1.0 --title v0.1.0 --notes "MVP: number, datetime, text, select, services, sensores, options flow"
```

## 4. Instalar em outra casa

1. HACS → três pontos → **Custom repositories**
2. URL do repositório, categoria **Integration**
3. Instalar, reiniciar o HA
4. Configurações → Dispositivos e serviços → **Adicionar integração** → Rotina
5. Preencher slug, nome e áreas

## O que a validação do HACS costuma exigir

- `hacs.json` na raiz (presente)
- `custom_components/<dominio>/manifest.json` com `version` (presente)
- licença (MIT, presente)
- descrição e tópicos no GitHub
- issues habilitadas
- release com tag semântica (`v0.1.0`)

Referência: `github.com/hacs/action` (workflow `validate`).
