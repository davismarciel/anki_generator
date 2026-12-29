# Anki Generator

Aplicação local para validar listas de termos e gerar decks `.apkg` prontos para importar no Anki.

## Recursos

- Prévia e validação de cada linha antes da exportação.
- Colagem de texto ou upload de CSV, TSV e TXT.
- Detecção automática de vírgula, ponto e vírgula ou tabulação.
- Suporte a CSV com aspas e separadores dentro do conteúdo.
- Política explícita para cards duplicados.
- Cards básicos ou nos dois sentidos.
- Tags, subdecks, tema e tamanho da fonte.
- IDs determinísticos para reimportações previsíveis.
- Rascunho salvo no navegador e confirmação após o download.
- Interface responsiva e acessível por teclado.
- CLI e interface web usando o mesmo parser e gerador.

## Requisitos

- Python 3.14+
- [uv](https://docs.astral.sh/uv/) ou um ambiente Python com Flask e genanki

## Executar a interface web

```bash
uv sync
uv run app.py
```

A aplicação fica disponível em `http://127.0.0.1:5000`.

O modo de depuração não é ativado por padrão. Para desenvolvimento:

```bash
ANKI_GENERATOR_DEBUG=1 uv run app.py
```

## Formato dos dados

Cada registro deve ter exatamente duas colunas: frente e verso.

```csv
frente,verso
안녕하세요,olá
"hello, world","olá, mundo"
```

Na interface, marque “Primeira linha é cabeçalho” quando necessário. Linhas inválidas bloqueiam o download e aparecem com o motivo exato; duplicatas podem ser ignoradas ou mantidas.

## Gerar pela CLI

O comportamento anterior continua disponível:

```bash
uv run generator.py
```

Por padrão, o comando lê `cards.csv`, considera a primeira linha como cabeçalho e grava `deck.apkg`.

Exemplo completo:

```bash
uv run generator.py vocabulario.tsv \
  --output coreano.apkg \
  --deck-name "Coreano" \
  --subdeck "Unidade 01" \
  --delimiter tab \
  --note-type bidirectional \
  --tags "idiomas coreano"
```

Use `uv run generator.py --help` para ver todas as opções.

## Testes

```bash
uv run python -m unittest discover -v
```

Os testes cobrem parsing, CSV com aspas, separadores, duplicatas, IDs, conteúdo do pacote, cards bidirecionais e endpoints HTTP.

## Estrutura

```text
anki_generator/
  domain/cards.py       # parsing e validação por linha
  services/anki.py      # modelos, IDs e geração do .apkg
  web/routes.py         # endpoints web e API de prévia
  templates/index.html
  static/css/app.css
  static/js/app.js
tests/
app.py                  # entrada da interface web
generator.py            # entrada compatível da CLI
```

## Limites

- O upload é limitado a 5 MB.
- A aplicação não envia dados a serviços externos.
- Áudio/TTS e mídia incorporada ainda não fazem parte desta versão.
