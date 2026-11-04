"""
Abas guardadas para a 2ª entrega: Linha do tempo e Idade × demanda. O app não usa este arquivo.

Para trazer uma aba de volta:
  1. Copie para app.py o bloco do eixo de anos, a figura e a aba dela.
  2. Coloque a aba na lista de dcc.Tabs.
  3. Acrescente o Input do gráfico no callback mostrar_livros, com a função de clique dela.

Para conferir que o código continua funcionando: python reserva_entrega2.py
"""
import plotly.express as px
from dash import dcc, html

from app import CORES, MARCADORES, MARCAS, grafico_de_livros, livros, marcas_log

# Poucos livros são anteriores a 1900. A linha do tempo e a dispersão abrem nesse ano para os outros não ficarem
# espremidos; o clique duplo no gráfico mostra todos os anos.
ANO_INICIAL = 1900
eixo_de_anos = [ANO_INICIAL, livros["ano"].max() + 1]
livros_antigos = (livros["ano"] < ANO_INICIAL).sum()

# Linha do tempo: livros publicados por ano, uma linha por gênero
anos = range(livros["ano"].min(), livros["ano"].max() + 1)
# Tabela ano x gênero com 0 nos anos sem livro (senão a linha ligaria direto os anos com livros)
por_ano = (livros.groupby(["ano", "genero"]).size().unstack(fill_value=0).reindex(anos, fill_value=0)
           .stack().reset_index(name="livros"))
linha = px.line(por_ano, x="ano", y="livros", color="genero", symbol="genero", markers=True, custom_data=["genero"],
                color_discrete_map=CORES, symbol_map=MARCADORES, category_orders={"genero": list(CORES)},
                labels={"ano": "Ano de publicação", "livros": "Livros", "genero": "Gênero"})
linha.update_xaxes(range=eixo_de_anos)
linha.update_layout(height=460, hovermode="closest")  # o clique pega o ponto clicado, não o ano inteiro

aba_linha = dcc.Tab(label="Linha do tempo", children=[
    html.H3("Quantos livros de cada gênero foram publicados por ano?"),
    html.P("Cada linha é um gênero, e a altura mostra quantos livros dele foram publicados em cada ano. Clique "
           "num ponto para ver os livros daquele gênero e ano; clique num gênero da legenda para escondê-lo "
           f"ou mostrá-lo. O gráfico abre em {ANO_INICIAL}; clique duas vezes nele para ver também os "
           f"{livros_antigos} livros mais antigos."),
    dcc.Graph(id="linha", figure=linha),
])


def livros_da_linha(clique):
    """Clique na linha do tempo: os livros daquele gênero e ano."""
    ponto = clique["points"][0]
    genero, ano = ponto["customdata"][0], ponto["x"]
    return livros[(livros["genero"] == genero) & (livros["ano"] == ano)], f"{genero} em {ano}"


# Idade × demanda: ano de publicação x empréstimos, um ponto por livro
pontos = livros.copy()
# Muitos livros têm o mesmo ano e os mesmos empréstimos: cada pilha é distribuída por igual dentro do ano,
# para dar para clicar em cada livro. Um livro sozinho fica exatamente no seu ano.
pilhas = pontos.groupby(["ano", "emprestimos"])
pontos["ano_espalhado"] = pontos["ano"] + 0.8 * ((pilhas.cumcount() + 0.5) / pilhas["id"].transform("size") - 0.5)
dispersao = grafico_de_livros(pontos, "ano_espalhado", "emprestimos_log",
                              {"ano_espalhado": "Ano de publicação", "emprestimos_log": "Empréstimos"})
dispersao.update_xaxes(tickformat="d", range=eixo_de_anos)  # anos sem casas decimais nem separador de milhar
dispersao.update_yaxes(tickvals=marcas_log, ticktext=MARCAS)
dispersao.update_layout(height=520)

aba_dispersao = dcc.Tab(label="Idade × demanda", children=[
    html.H3("Livros antigos ainda são usados?"),
    html.P("Cada ponto é um livro: quanto mais à direita, mais recente; quanto mais alto, mais emprestado. Os "
           "empréstimos são o total acumulado, sem data, e o eixo é logarítmico. Livros com o mesmo ano e os "
           "mesmos empréstimos aparecem lado a lado dentro do ano. Clique num ponto para ver o livro; nas "
           "regiões com muitos pontos, arraste sobre o gráfico para dar zoom (clique duplo volta). O gráfico "
           f"abre em {ANO_INICIAL}; clique duas vezes nele para ver também os {livros_antigos} livros mais "
           "antigos."),
    dcc.Graph(id="dispersao", figure=dispersao),
])


def livro_da_dispersao(clique):
    """Clique na dispersão: o livro daquele ponto."""
    id_livro, titulo = clique["points"][0]["customdata"][:2]
    return livros[livros["id"] == id_livro], titulo


if __name__ == "__main__":
    print(f"Linha do tempo: {len(linha.data)} gêneros, {len(anos)} anos. Dispersão: {len(pontos)} livros.")
