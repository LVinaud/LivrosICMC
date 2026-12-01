# Livros do ICMC

Visualizações interativas dos livros da Biblioteca do ICMC-USP, feitas para o projeto da disciplina
SCC0252 – Visualização Computacional.

Os dados vêm da [Busca Integrada da USP](https://www.buscaintegrada.usp.br/primo_library/libweb/action/search.do?vid=USP).
A coleta cobre todos os anos do catálogo: são 10.695 registros, que viram 10.382 livros depois do tratamento.

O app tem cinco abas. Os filtros de gênero e anos de publicação ficam acima das abas e valem para os cinco
gráficos e para a tabela, então o recorte se mantém ao trocar de aba. Arrastar na Linha do tempo muda a faixa de
anos de todas as abas (linking + brushing) e dá zoom nela. A linha do tempo vai do livro mais antigo (1619) ao
mais recente. Clicar num gráfico mostra os livros correspondentes à seleção.

- **Empréstimos:** strip plot dos empréstimos por gênero, com um ponto por livro.
- **Origem:** mapa com o número de livros por país de publicação.
- **Onde a oferta não acompanha a demanda?:** dispersão entre o número de exemplares e os empréstimos por exemplar. Cada
  ponto é um título, somando os registros de mesmo título. Só aparecem os títulos com pelo menos 50 empréstimos, e o nome
  aparece ao passar o mouse.
- **Linha do tempo:** livros por ano de publicação, com uma linha por gênero.
- **Idade × demanda:** mapa de calor com os percentuais de livros de cada década por faixa de empréstimos
  acumulados. A escala de cor é logarítmica para realçar percentuais pequenos. Clique numa célula para ver
  os livros da faixa.

## Pastas

| Pasta | O que tem |
|---|---|
| `coleta/` | `coletar_livros_icmc.py`: baixa os registros da Busca Integrada e gera `dados/livros_icmc.csv`. |
| `processamento/` | `tratar_dados.py`: tira o que não é livro e os repetidos, define ano, país de publicação, gênero e idioma, e gera `dados/livros_tratados.csv`. |
| `dados/` | `livros_icmc.csv` (registros brutos) e `livros_tratados.csv` (usado pelo app). |
| `visualizacoes/` | O app em Dash: `app.py` (callbacks), `layout.py` (abas e filtros), `graficos.py` (figuras) e `dados.py` (carga do CSV). |
| `analise/` | `estatisticas.py`: imprime os números do relatório. |
| `analise_nacionalidades/` | Análise exploratória do país dos autores, que o app não usa: o notebook original de Bruno Figueiredo Lima, `nacionalidade_autores.py` (baseado nele) e `livros_autores.csv` (país do primeiro autor, encontrado em 654 livros). Tem README e dependências próprios. |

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
python coleta/coletar_livros_icmc.py  # cerca de 4 horas (estimativa, sem XMLs já baixados)
python processamento/tratar_dados.py
```

Para coletar só um período, passe os dois anos: `python coleta/coletar_livros_icmc.py 2015 2025`. Os XMLs baixados
ficam em `dados/pnx/`, fora do repositório, e são reaproveitados nas próximas execuções.
