"""
Visualizações dos livros da Biblioteca do ICMC (entrega 1).

- Empréstimos: strip plot dos empréstimos de cada livro, por gênero.
- Origem: mapa com o número de livros por país de publicação.
- Oferta × demanda: dispersão entre o número de exemplares e os empréstimos por exemplar.
Clicar num gráfico mostra os livros correspondentes na tabela no fim da página.
As abas Linha do tempo e Idade × demanda estão guardadas em reserva_entrega2.py.

Lê dados/livros_tratados.csv (gerado por processamento/tratar_dados.py).
Uso: python app.py   e abrir http://127.0.0.1:8050
"""
import os
import textwrap

import numpy as np
import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, ctx, dash_table, dcc, html

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
livros = pd.read_csv(os.path.join(PASTA, "livros_tratados.csv"))

# Aba de oferta: mínimo de empréstimos de um título para aparecer no gráfico e tamanho máximo dos nomes em destaque
MINIMO_EMPRESTIMOS = 50
TAMANHO_DO_NOME = 32
# Os nomes ficam à direita do ponto. Estes se chocariam com os vizinhos, então sobem ou descem alguns pixels.
AJUSTE_DOS_NOMES = {"Aprendendo Python": 6, "Fundamentos matemáticos para a…": 14, "Álgebra um curso de introdução": 6,
                    "Organização estruturada de…": -12}

# Uma cor por gênero, a mesma em todos os gráficos. Nesta ordem, cores vizinhas continuam
# distinguíveis por quem tem daltonismo (verificado com um simulador de daltonismo).
CORES = {"Computação": "#2a78d6", "Matemática": "#eb6834", "Educação": "#1baf7a", "Literatura": "#eda100",
         "História e biografias": "#e87ba4", "Estatística": "#008300", "Outros": "#a3a29c"}
# Um marcador por gênero, para distinguir os gêneros que se misturam num mesmo gráfico.
# Sem esta lista, o Plotly repete os marcadores a partir do 6º gênero.
MARCADORES = {"Computação": "circle", "Matemática": "diamond", "Educação": "square", "Literatura": "x",
              "História e biografias": "cross", "Estatística": "triangle-up", "Outros": "star"}

# Escala logarítmica nos empréstimos, porque a maioria tem poucos e poucos têm milhares. Somamos 1 porque log de 0
# não existe; assim os livros sem empréstimo aparecem, e as marcas do eixo mostram o número real.
MARCAS = [0, 1, 5, 10, 50, 100, 500, 1000, 5000]
marcas_log = [np.log10(m + 1) for m in MARCAS]
livros["emprestimos_log"] = np.log10(livros["emprestimos"] + 1)
# Mesmo título = mesmas letras, sem diferenciar maiúsculas, acentos e pontuação
livros["chave_titulo"] = (livros["titulo"].str.lower().str.normalize("NFKD").str.encode("ascii", "ignore")
                          .str.decode("ascii").str.replace(r"\W+", " ", regex=True).str.strip())


def grafico_de_livros(tabela, x, y, rotulos):
    """Um ponto por livro, com as mesmas cores, marcadores, texto do mouse e dados do clique em todas as abas."""
    figura = px.scatter(tabela, x=x, y=y, color="genero", symbol="genero",
                        custom_data=["id", "titulo", "ano", "emprestimos", "genero", "exemplares"],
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

# 3. Oferta x demanda: número de exemplares x empréstimos por exemplar, um ponto por título
# Registros de mesmo título (edições, volumes) somam exemplares e empréstimos. O nome e o gênero mostrados são os do
# registro mais emprestado.
por_titulo = (livros.sort_values("emprestimos", ascending=False).groupby("chave_titulo", as_index=False)
              .agg(titulo=("titulo", "first"), genero=("genero", "first"), registros=("id", "size"),
                   exemplares=("exemplares", "sum"), emprestimos=("emprestimos", "sum")))
# O mínimo também deixa de fora quem não tem exemplar registrado: nenhum desses livros tem empréstimos
por_titulo = por_titulo[por_titulo["emprestimos"] >= MINIMO_EMPRESTIMOS].copy()
por_titulo["por_exemplar"] = por_titulo["emprestimos"] / por_titulo["exemplares"]
oferta = px.scatter(por_titulo, x="exemplares", y="por_exemplar", color="genero", symbol="genero",
                    log_x=True, log_y=True,
                    custom_data=["chave_titulo", "titulo", "genero", "registros", "exemplares", "emprestimos"],
                    color_discrete_map=CORES, symbol_map=MARCADORES, category_orders={"genero": list(CORES)},
                    labels={"exemplares": "Exemplares", "por_exemplar": "Empréstimos por exemplar", "genero": "Gênero"})
oferta.update_traces(marker=dict(size=9, opacity=0.8, line=dict(width=0)),
                     hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} · %{customdata[3]} registro(s)<br>"
                                   "%{customdata[4]} exemplar(es) · %{customdata[5]} empréstimos<br>"
                                   "%{y:.1f} empréstimos por exemplar<extra></extra>")
oferta.update_xaxes(tickvals=[1, 2, 3, 5, 10, 20, 50, 100])
oferta.update_yaxes(tickvals=[1, 2, 5, 10, 20, 50, 100])
# Nome dos 10 títulos com mais empréstimos por exemplar. Em eixo log, a posição da anotação é o log do valor.
for destaque in por_titulo.nlargest(10, "por_exemplar").itertuples():
    nome = textwrap.shorten(destaque.titulo, TAMANHO_DO_NOME, placeholder="…")
    oferta.add_annotation(x=np.log10(destaque.exemplares), y=np.log10(destaque.por_exemplar), text=nome,
                          showarrow=False, xanchor="left", xshift=8, yshift=AJUSTE_DOS_NOMES.get(nome, 0),
                          font=dict(size=11))
oferta.update_layout(height=620)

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
        dcc.Tab(label="Onde a oferta não acompanha a demanda?", children=[
            html.H3("Onde a oferta não acompanha a demanda?"),
            html.P("Cada ponto é um título: os registros com o mesmo título, como edições e volumes, foram somados. Quanto "
                   "mais à esquerda, menos exemplares; quanto mais alto, mais empréstimos por exemplar. O canto superior "
                   "esquerdo reúne os títulos muito emprestados e com poucas cópias. Os dois eixos são logarítmicos. "
                   f"Só aparecem os {len(por_titulo)} títulos com pelo menos {MINIMO_EMPRESTIMOS} empréstimos, e os 10 "
                   "com mais empréstimos por exemplar têm o nome no gráfico. Clique num ponto para ver os livros "
                   "daquele título."),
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
              Input("distribuicao", "clickData"), Input("mapa", "clickData"), Input("oferta", "clickData"),
              Input("limpar", "n_clicks"))
def mostrar_livros(clique_distribuicao, clique_mapa, clique_oferta, _):
    """Mostra na tabela os livros do último gráfico clicado."""
    escolhidos, texto = livros, "Todos os livros"
    if ctx.triggered_id == "distribuicao":
        id_livro, titulo = clique_distribuicao["points"][0]["customdata"][:2]
        escolhidos, texto = livros[livros["id"] == id_livro], titulo
    elif ctx.triggered_id == "mapa":
        ponto = clique_mapa["points"][0]
        escolhidos, texto = livros[livros["pais_iso3"] == ponto["location"]], f"Publicados em: {ponto['hovertext']}"
    elif ctx.triggered_id == "oferta":
        chave, titulo = clique_oferta["points"][0]["customdata"][:2]
        escolhidos, texto = livros[livros["chave_titulo"] == chave], titulo
    escolhidos = escolhidos.sort_values("emprestimos", ascending=False)
    return f"{texto} ({len(escolhidos)} livro(s))", escolhidos[list(COLUNAS)].to_dict("records")


if __name__ == "__main__":
    app.run(debug=True)
