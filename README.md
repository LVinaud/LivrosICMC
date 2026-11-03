# Livros do ICMC

Visualizações interativas dos livros da Biblioteca do ICMC-USP, feitas para o projeto da disciplina
SCC0252 – Visualização Computacional.

Os dados vêm da [Busca Integrada da USP](https://www.buscaintegrada.usp.br/primo_library/libweb/action/search.do?vid=USP).
A coleta atual cobre as publicações de 2015 a 2025: são 511 registros, que viram 402 livros depois do tratamento.

O app tem quatro abas, e clicar num gráfico mostra os livros correspondentes na tabela no fim da página:

- **Empréstimos:** os 5 livros mais emprestados de cada gênero.
- **Origem:** mapa com o número de livros por país de publicação.
- **Linha do tempo:** livros publicados por ano e gênero.
- **Idade × demanda:** dispersão entre o ano de publicação e os empréstimos de cada livro.

## Pastas

| Pasta | O que tem |
|---|---|
| `coleta/` | `coletar_livros_icmc.py`: baixa os registros da Busca Integrada e gera `dados/livros_icmc.csv`. |
| `processamento/` | `tratar_dados.py`: tira o que não é livro e os repetidos, define ano, país, gênero e idioma, e gera `dados/livros_tratados.csv`. |
| `dados/` | `livros_icmc.csv` (registros brutos), `livros_tratados.csv` (usado pelo app) e `livros_autores.csv` (país dos autores, gerado pelo notebook com 84 registros; o app não usa). |
| `visualizacoes/` | `app.py`: o app em Dash. |
| `analise/` | `estatisticas.py`: imprime os números do relatório. |
| `analise_nacionalidades/` | Notebook que procura o país dos autores em APIs externas. Tem README e dependências próprios. |

## Como rodar

Os CSVs já estão no repositório, então não é preciso coletar nada para abrir o app.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python visualizacoes/app.py
```

Depois abra http://localhost:8050.

Para ver os números do relatório:

```bash
python analise/estatisticas.py
```

Para refazer os dados (estes comandos substituem os CSVs de `dados/`):

```bash
python coleta/coletar_livros_icmc.py 2015 2025
python processamento/tratar_dados.py
```

Sem os dois anos, o coletor busca o catálogo inteiro, o que leva horas. Os XMLs baixados ficam em `dados/pnx/`,
fora do repositório, e são reaproveitados nas próximas execuções.
