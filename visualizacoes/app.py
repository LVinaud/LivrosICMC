"""
Visualizações dos livros da Biblioteca do ICMC (entrega 1).

- Empréstimos: strip plot dos empréstimos de cada livro, por gênero.
- Origem: mapa com o número de livros por país de publicação.
- Linha do tempo: livros publicados por ano e gênero.
- Idade × demanda: dispersão entre o ano de publicação e os empréstimos de cada livro.
- Oferta × demanda: dispersão entre o número de exemplares e os empréstimos por exemplar.
Clicar num gráfico mostra os livros correspondentes na tabela no fim da página.

Lê dados/livros_tratados.csv (gerado por processamento/tratar_dados.py).
Uso: python app.py   e abrir http://127.0.0.1:8050
"""
import os

import numpy as np
import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, ctx, dash_table, dcc, html

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
livros = pd.read_csv(os.path.join(PASTA, "livros_tratados.csv"))

# Uma cor por gênero, a mesma em todos os gráficos. Nesta ordem, cores vizinhas continuam
# distinguíveis por quem tem daltonismo (verificado com um simulador de daltonismo).
CORES = {"Computação": "#2a78d6", "Matemática": "#eb6834", "Educação": "#1baf7a", "Literatura": "#eda100",
         "História e biografias": "#e87ba4", "Estatística": "#008300", "Outros": "#a3a29c"}
# Um marcador por gênero na linha do tempo e na dispersão, onde os gêneros se misturam.
# Sem esta lista, o Plotly repete os marcadores a partir do 6º gênero.
MARCADORES = {"Computação": "circle", "Matemática": "diamond", "Educação": "square", "Literatura": "x",
              "História e biografias": "cross", "Estatística": "triangle-up", "Outros": "star"}

# Escala logarítmica nos empréstimos, porque a maioria tem poucos e poucos têm milhares. Somamos 1 porque log de 0
# não existe; assim os livros sem empréstimo aparecem, e as marcas do eixo mostram o número real.
MARCAS = [0, 1, 5, 10, 50, 100, 500, 1000, 5000]
marcas_log = [np.log10(m + 1) for m in MARCAS]
livros["emprestimos_log"] = np.log10(livros["emprestimos"] + 1)
# Sem exemplar registrado não dá para dividir: fica vazio
livros["por_exemplar"] = livros["emprestimos"] / livros["exemplares"].replace(0, np.nan)

# Poucos livros são anteriores a 1900. A linha do tempo e a dispersão abrem nesse ano para os outros não ficarem
# espremidos; o clique duplo no gráfico mostra todos os anos.
ANO_INICIAL = 1900
eixo_de_anos = [ANO_INICIAL, livros["ano"].max() + 1]
livros_antigos = (livros["ano"] < ANO_INICIAL).sum()


def grafico_de_livros(tabela, x, y, rotulos):
    """Um ponto por livro, com as mesmas cores, marcadores, texto do mouse e dados do clique em todas as abas."""
    figura = px.scatter(tabela, x=x, y=y, color="genero", symbol="genero",
                        custom_data=["id", "titulo", "ano", "emprestimos", "genero", "exemplares", "por_exemplar"],
                        color_discrete_map=CORES, symbol_map=MARCADORES, category_orders={"genero": list(CORES)},
                        labels={**rotulos, "genero": "Gênero"})
    # Sem contorno: com milhares de pontos, um contorno branco apaga as regiões densas
    figura.update_traces(marker=dict(size=7, opacity=0.75, line=dict(width=0)),
                         hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[4]} · %{customdata[2]}<br>"
                                       "%{customdata[3]} empréstimos · %{customdata[5]} exemplar(es)<extra></extra>")
    return figura


# 1. Strip plot: empréstimos por gênero, um ponto por livro
# Gêneros do que tem mais empréstimos (em cima) para o que tem menos
ordem_generos = livros.groupby("genero")["emprestimos"].sum().sort_values(ascending=False).index.tolist()
faixas = livros.copy()
# Jitter: cada livro cai numa altura sorteada dentro da faixa do gênero, para os pontos não ficarem um sobre
# o outro. A semente fixa mantém os pontos sempre no mesmo lugar.
sorteio = np.random.default_rng(0)
faixas["posicao"] = faixas["genero"].map(ordem_generos.index) + sorteio.uniform(-0.35, 0.35, len(faixas))
distribuicao = grafico_de_livros(faixas, "emprestimos_log", "posicao", {"emprestimos_log": "Empréstimos", "posicao": ""})
distribuicao.update_xaxes(tickvals=marcas_log, ticktext=MARCAS)
distribuicao.update_yaxes(tickvals=list(range(len(ordem_generos))), ticktext=ordem_generos, autorange="reversed",
                          showgrid=False, zeroline=False)
distribuicao.update_layout(height=620, showlegend=False)  # o eixo já diz o gênero de cada faixa

# 2. Mapa: livros por país de publicação. A cor usa escala logarítmica (1, 10, 100...) porque poucos países
#    concentram a maioria dos livros; numa escala comum todos os outros ficariam iguais.
por_pais = livros.groupby(["pais_iso3", "pais"]).size().reset_index(name="livros")
mapa = px.choropleth(por_pais, locations="pais_iso3", color=np.log10(por_pais["livros"]), hover_name="pais",
                     custom_data=["livros"], projection="natural earth",
                     color_continuous_scale=["#86b6ef", "#0d366b"])  # um só tom de azul, bom para daltônicos
mapa.update_traces(hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]} livros<extra></extra>")
mapa.update_coloraxes(colorbar=dict(title="Livros", tickvals=[0, 1, 2, 3], ticktext=["1", "10", "100", "1000"]))
mapa.update_geos(fitbounds=False)  # sem isto, o Plotly enquadra só os países com dados e centra o mapa no Pacífico
mapa.update_layout(height=520, margin=dict(l=0, r=0, t=0, b=0))

# 3. Linha do tempo: livros publicados por ano, uma linha por gênero
anos = range(livros["ano"].min(), livros["ano"].max() + 1)
# Tabela ano x gênero com 0 nos anos sem livro (senão a linha ligaria direto os anos com livros)
por_ano = (livros.groupby(["ano", "genero"]).size().unstack(fill_value=0).reindex(anos, fill_value=0)
           .stack().reset_index(name="livros"))
linha = px.line(por_ano, x="ano", y="livros", color="genero", symbol="genero", markers=True, custom_data=["genero"],
                color_discrete_map=CORES, symbol_map=MARCADORES, category_orders={"genero": list(CORES)},
                labels={"ano": "Ano de publicação", "livros": "Livros", "genero": "Gênero"})
linha.update_xaxes(range=eixo_de_anos)
linha.update_layout(height=460, hovermode="closest")  # o clique pega o ponto clicado, não o ano inteiro

# 4. Dispersão: ano de publicação x empréstimos, um ponto por livro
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

# 5. Oferta x demanda: número de exemplares x empréstimos por exemplar, um ponto por livro
com_exemplar = livros[livros["exemplares"] > 0].copy()
com_exemplar["por_exemplar_log"] = np.log10(com_exemplar["por_exemplar"] + 1)
# A maioria tem 1 exemplar: o jitter separa os pontos de cada coluna
com_exemplar["exemplares_espalhados"] = com_exemplar["exemplares"] + sorteio.uniform(-0.3, 0.3, len(com_exemplar))
oferta = grafico_de_livros(com_exemplar, "exemplares_espalhados", "por_exemplar_log",
                           {"exemplares_espalhados": "Exemplares", "por_exemplar_log": "Empréstimos por exemplar"})
oferta.update_traces(hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[4]} · %{customdata[2]}<br>"
                                   "%{customdata[5]} exemplar(es) · %{customdata[3]} empréstimos<br>"
                                   "%{customdata[6]:.1f} empréstimos por exemplar<extra></extra>")
oferta.update_xaxes(type="log", tickvals=[1, 2, 3, 5, 10, 20, 50, 100])
oferta.update_yaxes(tickvals=marcas_log, ticktext=MARCAS)
oferta.update_layout(height=520)

COLUNAS ={"titulo": "Título", "autores": "Autores", "ano": "Ano", "genero": "Gênero", "pais": "País",
           "idioma": "Idioma", "exemplares": "Exemplares", "emprestimos": "Empréstimos"}

app = Dash(__name__, title="Livros do ICMC")
app.layout = html.Div(style={"fontFamily": "sans-serif", "maxWidth": "1200px", "margin": "auto"}, children=[
    html.H1("Livros da Biblioteca do ICMC"),
    html.P(f"{len(livros)} livros. Clique nos gráficos para ver os livros na tabela no fim da página."),
    dcc.Tabs([
        dcc.Tab(label="Empréstimos", children=[
            html.H3("Como os empréstimos se distribuem em cada gênero?"),
            html.P("Cada ponto é um livro, e quanto mais à direita, mais emprestado. A altura dentro da faixa do gênero "
                   "é sorteada, só para separar os pontos. A escala é logarítmica, e os livros sem empréstimo ficam "
                   "no 0. Os gêneros vão do que tem mais empréstimos para o que tem menos. Clique num ponto para ver "
                   "o livro; nas regiões com muitos pontos, arraste sobre o gráfico para dar zoom (clique duplo volta)."),
            dcc.Graph(id="distribuicao", figure=distribuicao),
        ]),
        dcc.Tab(label="Origem", children=[
            html.H3("De onde vêm os livros do acervo?"),
            html.P("Cada país é pintado pelo número de livros publicados lá: quanto mais escuro, mais livros. A escala "
                   "de cor é logarítmica (1, 10, 100...) porque poucos países concentram a maioria dos livros. Clique "
                   "num país para ver os livros."),
            dcc.Graph(id="mapa", figure=mapa),
        ]),
        dcc.Tab(label="Linha do tempo", children=[
            html.H3("Quantos livros de cada gênero foram publicados por ano?"),
            html.P("Cada linha é um gênero, e a altura mostra quantos livros dele foram publicados em cada ano. Clique "
                   "num ponto para ver os livros daquele gênero e ano; clique num gênero da legenda para escondê-lo "
                   f"ou mostrá-lo. O gráfico abre em {ANO_INICIAL}; clique duas vezes nele para ver também os "
                   f"{livros_antigos} livros mais antigos."),
            dcc.Graph(id="linha", figure=linha),
        ]),
        dcc.Tab(label="Idade × demanda", children=[
            html.H3("Livros antigos ainda são usados?"),
            html.P("Cada ponto é um livro: quanto mais à direita, mais recente; quanto mais alto, mais emprestado. Os "
                   "empréstimos são o total acumulado, sem data, e o eixo é logarítmico. Livros com o mesmo ano e os "
                   "mesmos empréstimos aparecem lado a lado dentro do ano. Clique num ponto para ver o livro; nas "
                   "regiões com muitos pontos, arraste sobre o gráfico para dar zoom (clique duplo volta). O gráfico "
                   f"abre em {ANO_INICIAL}; clique duas vezes nele para ver também os {livros_antigos} livros mais "
                   "antigos."),
            dcc.Graph(id="dispersao", figure=dispersao),
        ]),
        dcc.Tab(label="Onde a oferta não acompanha a demanda?", children=[
            html.H3("Onde a oferta não acompanha a demanda?"),
            html.P("Cada ponto é um livro: quanto mais à esquerda, menos exemplares; quanto mais alto, mais empréstimos "
                   "por exemplar. O canto superior esquerdo reúne os livros muito emprestados e com poucas cópias. Os "
                   "dois eixos são logarítmicos, e os pontos são espalhados um pouco na horizontal para não ficarem um "
                   "sobre o outro. Clique num ponto para ver o livro; nas regiões com muitos pontos, arraste sobre o "
                   f"gráfico para dar zoom (clique duplo volta). {len(livros) - len(com_exemplar)} livro(s) sem "
                   "exemplar registrado não aparecem."),
            dcc.Graph(id="oferta", figure=oferta),
        ]),
    ]),
    html.H3(id="titulo-tabela"),
    html.Button("Mostrar todos os livros", id="limpar"),
    dash_table.DataTable(id="tabela", columns=[{"id": c, "name": n} for c, n in COLUNAS.items()],
                         page_size=15, sort_action="native", filter_action="native",
                         style_cell={"textAlign": "left", "whiteSpace": "normal", "height": "auto"}),
])


@app.callback(Output("titulo-tabela", "children"), Output("tabela", "data"),
              Input("distribuicao", "clickData"), Input("mapa", "clickData"), Input("linha", "clickData"),
              Input("dispersao", "clickData"), Input("oferta", "clickData"), Input("limpar", "n_clicks"))
def mostrar_livros(clique_distribuicao, clique_mapa, clique_linha, clique_dispersao, clique_oferta, _):
    """Mostra na tabela os livros do último gráfico clicado."""
    escolhidos, texto = livros, "Todos os livros"
    # Nestes gráficos, cada ponto é um livro
    cliques_em_livro = {"distribuicao": clique_distribuicao, "dispersao": clique_dispersao, "oferta": clique_oferta}
    if ctx.triggered_id in cliques_em_livro:
        id_livro, titulo = cliques_em_livro[ctx.triggered_id]["points"][0]["customdata"][:2]
        escolhidos, texto = livros[livros["id"] == id_livro], titulo
    elif ctx.triggered_id == "mapa":
        ponto = clique_mapa["points"][0]
        escolhidos, texto = livros[livros["pais_iso3"] == ponto["location"]], f"Publicados em: {ponto['hovertext']}"
    elif ctx.triggered_id == "linha":
        ponto = clique_linha["points"][0]
        genero, ano = ponto["customdata"][0], ponto["x"]
        escolhidos, texto = livros[(livros["genero"] == genero) & (livros["ano"] == ano)], f"{genero} em {ano}"
    escolhidos = escolhidos.sort_values("emprestimos", ascending=False)
    return f"{texto} ({len(escolhidos)} livro(s))", escolhidos[list(COLUNAS)].to_dict("records")


if __name__ == "__main__":
    app.run(debug=True)
