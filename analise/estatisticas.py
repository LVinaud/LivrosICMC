"""
Imprime os números para o relatório, a partir de dados/livros_tratados.csv.

Uso: python estatisticas.py
"""
import os

import pandas as pd

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
livros = pd.read_csv(os.path.join(PASTA, "livros_tratados.csv"))


def spearman(tabela):
    """Correlação de Spearman entre o ano de publicação e os empréstimos."""
    return tabela[["ano", "emprestimos"]].corr(method="spearman").iloc[0, 1]


print("== Empréstimos por gênero ==")
por_genero = livros.groupby("genero")["emprestimos"].agg(total="sum", mediana="median")
print(por_genero.sort_values("total", ascending=False).to_string())
print(f"Todos: total {livros['emprestimos'].sum()}, mediana {livros['emprestimos'].median()}")

print("\n== Livros com zero empréstimos ==")
sem_emprestimo = livros["emprestimos"] == 0
print(f"{sem_emprestimo.sum()} de {len(livros)} ({sem_emprestimo.mean():.1%})")

print("\n== 5 livros mais emprestados ==")
for livro in livros.nlargest(5, "emprestimos").itertuples():
    print(f"{livro.emprestimos}  {livro.titulo} ({livro.ano}, {livro.genero})")

print("\n== Livros por país (5 maiores) ==")
for pais, quantidade in livros["pais"].value_counts().head(5).items():
    print(f"{quantidade}  {pais}")

print("\n== Correlação de Spearman entre ano e empréstimos ==")
print(f"Geral: {spearman(livros):.3f} (n = {len(livros)})")
for genero, tabela in livros.groupby("genero"):
    print(f"{genero}: {spearman(tabela):.3f} (n = {len(tabela)})")
