# Livros do ICMC

Visualizações interativas dos livros da Biblioteca do ICMC-USP, feitas para o projeto da disciplina
SCC0252 – Visualização Computacional.

Os dados vêm da [Busca Integrada da USP](https://www.buscaintegrada.usp.br/primo_library/libweb/action/search.do?vid=USP).
A coleta cobre todos os anos do catálogo: são 10.695 registros, que viram 10.382 livros depois do tratamento.

O app tem três abas, e clicar num gráfico mostra os livros correspondentes na tabela no fim da página:

- **Empréstimos:** strip plot dos empréstimos por gênero, com um ponto por livro.
- **Origem:** mapa com o número de livros por país de publicação.
- **Onde a oferta não acompanha a demanda?:** dispersão entre o número de exemplares e os empréstimos por exemplar. Cada
  ponto é um título, somando os registros de mesmo título. Só aparecem os títulos com pelo menos 50 empréstimos. Entre os
  10 com mais empréstimos por exemplar, os que têm até 3 exemplares têm o nome no gráfico; os outros nomes aparecem ao
  passar o mouse.

## Pastas

| Pasta | O que tem |
|---|---|
| `coleta/` | `coletar_livros_icmc.py`: baixa os registros da Busca Integrada e gera `dados/livros_icmc.csv`. |
| `processamento/` | `tratar_dados.py`: tira o que não é livro e os repetidos, define ano, país, gênero e idioma, junta o país do autor e gera `dados/livros_tratados.csv`. `nacionalidade_autores.py`: procura o país do primeiro autor em APIs externas e gera `dados/livros_autores.csv`. |
| `dados/` | `livros_icmc.csv` (registros brutos), `livros_tratados.csv` (usado pelo app) e `livros_autores.csv` (país do primeiro autor, encontrado em 654 livros; o app não usa). |
| `visualizacoes/` | `app.py`: o app em Dash. `reserva_entrega2.py`: código das abas Linha do tempo e Idade × demanda, guardado para a 2ª entrega; o app não usa. |
| `analise/` | `estatisticas.py`: imprime os números do relatório. |
| `analise_nacionalidades/` | Notebook original de Bruno Figueiredo Lima, em que `nacionalidade_autores.py` se baseia. Tem README e dependências próprios. |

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
python coleta/coletar_livros_icmc.py           # cerca de 4 horas (estimativa, sem XMLs já baixados)
python processamento/tratar_dados.py
python processamento/nacionalidade_autores.py  # cerca de 17 horas (estimativa); lê o CSV do passo anterior
python processamento/tratar_dados.py           # junta o país do autor
```

Para coletar só um período, passe os dois anos: `python coleta/coletar_livros_icmc.py 2015 2025`. Os XMLs baixados
ficam em `dados/pnx/`, fora do repositório, e são reaproveitados nas próximas execuções.
