"""Carrega o CSV e prepara as colunas usadas nas visualizações."""

from pathlib import Path

import numpy as np
import pandas as pd

PASTA_DADOS = Path(__file__).resolve().parent.parent / "dados"
livros = pd.read_csv(PASTA_DADOS / "livros_tratados.csv")

ANO_INICIAL = 1900
ANO_MIN, ANO_MAX = int(livros["ano"].min()), int(livros["ano"].max())
ANOS = range(ANO_MIN, ANO_MAX + 1)
TODOS_OS_ANOS = [ANO_MIN, ANO_MAX]
MARCAS_ANOS = {ano: str(ano) for ano in ANOS if ano in TODOS_OS_ANOS or ano % 50 == 0}
FAIXAS = ["0", "1–4", "5–9", "10–24", "25–49", "50–74", "75–99", "100–149",
          "150–249", "250–499", "500–999", "1.000+"]
LIMITES_FAIXAS = [-1, 0, 4, 9, 24, 49, 74, 99, 149, 249, 499, 999, np.inf]

# O +1 mantém no gráfico os livros com zero empréstimos.
livros["emprestimos_log"] = np.log10(livros["emprestimos"] + 1)

# Agrupa títulos que diferem apenas em maiúsculas, acentos ou pontuação.
livros["chave_titulo"] = (livros["titulo"].str.lower().str.normalize("NFKD").str.encode("ascii", "ignore")
                          .str.decode("ascii").str.replace(r"\W+", " ", regex=True).str.strip())

ORDEM_GENEROS = livros.groupby("genero")["emprestimos"].sum().sort_values(ascending=False).index.tolist()
# A semente fixa mantém os pontos no mesmo lugar ao mudar os filtros.
sorteio = np.random.default_rng(0)
livros["posicao"] = livros["genero"].map(ORDEM_GENEROS.index) + sorteio.uniform(-0.35, 0.35, len(livros))

livros["decada"] = livros["ano"] // 10 * 10
livros["faixa"] = pd.cut(livros["emprestimos"], LIMITES_FAIXAS, labels=FAIXAS)


def filtrar_livros(tabela, generos, periodo):
    if generos:
        tabela = tabela[tabela["genero"].isin(generos)]
    if periodo:
        tabela = tabela[tabela["ano"].between(*periodo)]
    return tabela
