"""
Imprime os números para o relatório, a partir de dados/livros_tratados.csv.

Uso: python estatisticas.py
"""
import os

import pandas as pd

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
livros = pd.read_csv(os.path.join(PASTA, "livros_tratados.csv"))
producao = livros["chamada_icmc"].fillna("").str.startswith("PROD")  # produção intelectual do ICMC


def spearman(tabela):
    """Correlação de Spearman entre o ano de publicação e os empréstimos."""
    return tabela[["ano", "emprestimos"]].corr(method="spearman").iloc[0, 1]


print("== Total de livros ==")
print(f"{len(livros)} livros, {producao.sum()} deles da produção intelectual (PROD)")

print("\n== Livros e empréstimos por gênero ==")
por_genero = livros.groupby("genero")["emprestimos"].agg(livros="size", total="sum", mediana="median")
print(por_genero.sort_values("total", ascending=False).to_string())
print(f"Todos: total {livros['emprestimos'].sum()}, mediana {livros['emprestimos'].median()}")

print("\n== Livros com zero empréstimos ==")
sem_emprestimo = livros["emprestimos"] == 0
print(f"Com PROD: {sem_emprestimo.sum()} de {len(livros)} ({sem_emprestimo.mean():.1%})")
print(f"Sem PROD: {sem_emprestimo[~producao].sum()} de {(~producao).sum()} ({sem_emprestimo[~producao].mean():.1%})")

print("\n== 5 livros mais emprestados ==")
for livro in livros.nlargest(5, "emprestimos").itertuples():
    print(f"{livro.emprestimos}  {livro.titulo} ({livro.ano}, {livro.genero})")

print("\n== Livros por país (10 maiores) ==")
for pais, quantidade in livros["pais"].value_counts().head(10).items():
    print(f"{quantidade}  {pais}")
print(f"Países diferentes: {livros['pais'].nunique()} | livros sem país: {livros['pais'].isna().sum()}")

print("\n== Correlação de Spearman entre ano e empréstimos ==")
print(f"Geral: {spearman(livros):.3f} (n = {len(livros)})")
print(f"Geral sem PROD: {spearman(livros[~producao]):.3f} (n = {(~producao).sum()})")
for genero, tabela in livros.groupby("genero"):
    print(f"{genero}: {spearman(tabela):.3f} (n = {len(tabela)})")

print("\n== Livros por década ==")
for decada, quantidade in (livros["ano"] // 10 * 10).value_counts().sort_index().items():
    print(f"{decada}: {quantidade}")

print("\n== Cobertura da nacionalidade dos autores ==")
com_pais_autor = livros["pais_autor"].notna()
print(f"{com_pais_autor.sum()} de {len(livros)} ({com_pais_autor.mean():.1%})")

print("\n== 10 livros com mais empréstimos por exemplar ==")
com_exemplar = livros[livros["exemplares"] > 0].copy()
com_exemplar["por_exemplar"] = com_exemplar["emprestimos"] / com_exemplar["exemplares"]
for livro in com_exemplar.nlargest(10, "por_exemplar").itertuples():
    print(f"{livro.por_exemplar:.1f}  ({livro.emprestimos} empréstimos, {livro.exemplares} exemplar(es))  "
          f"{livro.titulo} ({livro.ano}, {livro.genero})")
print(f"Livros sem exemplar registrado: {(livros['exemplares'] == 0).sum()}")
