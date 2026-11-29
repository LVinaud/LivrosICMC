"""App em Dash com cinco visualizações coordenadas dos livros da Biblioteca do ICMC.
Lê dados/livros_tratados.csv. Uso: python visualizacoes/app.py e abrir http://127.0.0.1:8050"""
import math
import os

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, ctx, dash_table, dcc, html, no_update

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
livros = pd.read_csv(os.path.join(PASTA, "livros_tratados.csv"))

MINIMO_EMPRESTIMOS = 50  # aba de oferta: mínimo de empréstimos para um título aparecer
ANO_INICIAL = 1900
ANO_MIN, ANO_MAX = int(livros["ano"].min()), int(livros["ano"].max())
ANOS = range(ANO_MIN, ANO_MAX + 1)

# Uma cor por gênero; nesta ordem, cores vizinhas continuam distinguíveis por quem tem daltonismo
CORES = {"Computação": "#2a78d6", "Matemática": "#eb6834", "Educação": "#1baf7a", "Literatura": "#eda100",
         "História e biografias": "#e87ba4", "Estatística": "#008300", "Outros": "#a3a29c"}
# Um marcador por gênero; sem esta lista, o Plotly repete os marcadores a partir do 6º gênero
MARCADORES = {"Computação": "circle", "Matemática": "diamond", "Educação": "square", "Literatura": "x",
              "História e biografias": "cross", "Estatística": "triangle-up", "Outros": "star"}

# Empréstimos em escala log, porque a maioria tem poucos e poucos têm milhares. Somamos 1 porque log de 0 não
# existe; assim os livros sem empréstimo aparecem, e as marcas do eixo mostram o número real.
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


# 1. Strip plot: empréstimos por gênero, um ponto por livro. Gêneros com mais empréstimos ficam em cima.
ordem_generos = livros.groupby("genero")["emprestimos"].sum().sort_values(ascending=False).index.tolist()
# Jitter: altura sorteada dentro da faixa do gênero; a semente fixa mantém os pontos sempre no mesmo lugar
sorteio = np.random.default_rng(0)
livros["posicao"] = livros["genero"].map(ordem_generos.index) + sorteio.uniform(-0.35, 0.35, len(livros))
# Livros com os mesmos ano e empréstimos ficam lado a lado dentro do ano
pilhas = livros.groupby(["ano", "emprestimos"])
livros["ano_espalhado"] = livros["ano"] + 0.8 * ((pilhas.cumcount() + 0.5) / pilhas["id"].transform("size") - 0.5)


def grafico_vazio(mensagem, altura):
    figura = go.Figure()
    figura.add_annotation(text=mensagem, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    figura.update_xaxes(visible=False)
    figura.update_yaxes(visible=False)
    figura.update_layout(height=altura, plot_bgcolor="white")
    return figura


def grafico_distribuicao(tabela):
    figura = grafico_de_livros(tabela, "emprestimos_log", "posicao",
                              {"emprestimos_log": "Empréstimos", "posicao": ""})
    figura.update_xaxes(tickvals=marcas_log, ticktext=MARCAS)
    figura.update_yaxes(tickvals=list(range(len(ordem_generos))), ticktext=ordem_generos,
                        range=[len(ordem_generos) - 0.5, -0.5], showgrid=False, zeroline=False)
    figura.update_layout(height=620, showlegend=False)  # o eixo já diz o gênero de cada faixa
    return figura


def grafico_mapa(tabela):
    """Livros por país de publicação, com cor em escala logarítmica."""
    por_pais = tabela.groupby(["pais_iso3", "pais"]).size().reset_index(name="livros")
    if por_pais.empty:
        return grafico_vazio("Nenhum livro com país de publicação identificado no recorte.", 520)
    figura = px.choropleth(por_pais, locations="pais_iso3", color=np.log10(por_pais["livros"]), hover_name="pais",
                          custom_data=["livros"], projection="natural earth",
                          color_continuous_scale=["#86b6ef", "#0d366b"])
    figura.update_traces(hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]} livros<extra></extra>")
    figura.update_coloraxes(cmin=0, cmax=max(1, np.log10(por_pais["livros"].max())),
                            colorbar=dict(title="Livros", tickvals=[0, 1, 2, 3], ticktext=["1", "10", "100", "1000"]))
    figura.update_geos(fitbounds=False)
    figura.update_layout(height=520, margin=dict(l=0, r=0, t=0, b=0))
    return figura


def grafico_oferta(tabela):
    """Oferta × demanda: exemplares e empréstimos de registros do mesmo título são somados."""
    por_titulo = (tabela.sort_values("emprestimos", ascending=False).groupby("chave_titulo", as_index=False)
                  .agg(titulo=("titulo", "first"), genero=("genero", "first"), registros=("id", "size"),
                       exemplares=("exemplares", "sum"), emprestimos=("emprestimos", "sum")))
    por_titulo = por_titulo[(por_titulo["emprestimos"] >= MINIMO_EMPRESTIMOS) & (por_titulo["exemplares"] > 0)].copy()
    if por_titulo.empty:
        return grafico_vazio(f"Nenhum título com pelo menos {MINIMO_EMPRESTIMOS} empréstimos no recorte.", 620)
    por_titulo["por_exemplar"] = por_titulo["emprestimos"] / por_titulo["exemplares"]
    figura = px.scatter(por_titulo, x="exemplares", y="por_exemplar", color="genero", symbol="genero",
                        log_x=True, log_y=True,
                        custom_data=["chave_titulo", "titulo", "genero", "registros", "exemplares", "emprestimos"],
                        color_discrete_map=CORES, symbol_map=MARCADORES, category_orders={"genero": list(CORES)},
                        labels={"exemplares": "Exemplares", "por_exemplar": "Empréstimos por exemplar", "genero": "Gênero"})
    figura.update_traces(marker=dict(size=9, opacity=0.8, line=dict(width=0)),
                         hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} · %{customdata[3]} registro(s)<br>"
                                       "%{customdata[4]} exemplar(es) · %{customdata[5]} empréstimos<br>"
                                       "%{y:.1f} empréstimos por exemplar<extra></extra>")
    figura.update_xaxes(tickvals=[1, 2, 3, 5, 10, 20, 50, 100])
    figura.update_yaxes(tickvals=[1, 2, 5, 10, 20, 50, 100])
    figura.update_layout(height=620)
    return figura


def grafico_linha(tabela, periodo):
    """Linha do tempo: uma linha por gênero, com zero nos anos sem livros."""
    por_ano = (tabela.groupby(["ano", "genero"]).size().unstack(fill_value=0).reindex(ANOS, fill_value=0)
               .stack().reset_index(name="livros"))
    figura = px.line(por_ano, x="ano", y="livros", color="genero", symbol="genero", markers=True,
                     custom_data=["genero"], color_discrete_map=CORES, symbol_map=MARCADORES,
                     category_orders={"genero": list(CORES)},
                     labels={"ano": "Ano de publicação", "livros": "Livros", "genero": "Gênero"})
    figura.update_xaxes(range=[min(ANO_INICIAL, periodo[0]) if periodo else ANO_INICIAL, ANO_MAX + 1])
    figura.update_layout(height=460, hovermode="closest", dragmode="select", selectdirection="h",
                         uirevision="linha", selectionrevision=str(periodo))
    if periodo:
        figura.add_vrect(x0=periodo[0] - 0.5, x1=periodo[1] + 0.5, fillcolor=CORES["Computação"],
                         opacity=0.12, line_width=0, layer="below")
    return figura


def grafico_idade(tabela, periodo):
    """Idade × demanda: ano de publicação e empréstimos acumulados, um ponto por livro."""
    figura = grafico_de_livros(tabela, "ano_espalhado", "emprestimos_log",
                              {"ano_espalhado": "Ano de publicação", "emprestimos_log": "Empréstimos"})
    inicio, fim = periodo or (ANO_INICIAL, ANO_MAX + 1)
    figura.update_xaxes(tickformat="d", range=[inicio - 0.5, fim + 0.5])
    figura.update_yaxes(tickvals=marcas_log, ticktext=MARCAS)
    figura.update_layout(height=520)
    return figura


def filtrar_livros(tabela, generos, periodo):
    if generos:
        tabela = tabela[tabela["genero"].isin(generos)]
    if periodo:
        tabela = tabela[tabela["ano"].between(*periodo)]
    return tabela

COLUNAS = {"titulo": "Título", "autores": "Autores", "ano": "Ano", "genero": "Gênero", "pais": "País",
           "idioma": "Idioma", "exemplares": "Exemplares", "emprestimos": "Empréstimos"}

app = Dash(__name__, title="Livros do ICMC")
app.layout = html.Div(style={"fontFamily": "sans-serif", "maxWidth": "1200px", "margin": "auto"}, children=[
    html.H1("Livros da Biblioteca do ICMC"),
    html.P(f"{len(livros)} livros. Escolha os gêneros abaixo ou arraste sobre a Linha do tempo para recortar por ano "
           "de publicação. Clique nos gráficos para ver os livros na tabela no fim da página."),
    html.Label("Filtrar por gênero", htmlFor="generos"),
    dcc.Dropdown(id="generos", options=list(CORES), multi=True, placeholder="Todos os gêneros"),
    html.Div(style={"display": "flex", "alignItems": "center", "gap": "12px", "margin": "12px 0"}, children=[
        html.Span(id="rotulo-periodo"),
        html.Button("Limpar anos", id="limpar-anos"),
    ]),
    dcc.Store(id="periodo"),
    dcc.Tabs([
        dcc.Tab(label="Empréstimos", children=[
            html.H3("Como os empréstimos se distribuem em cada gênero?"),
            html.P("Cada ponto é um livro, e quanto mais à direita, mais emprestado. A altura dentro da faixa do gênero "
                   "é sorteada, só para separar os pontos. A escala é logarítmica, e os livros sem empréstimo ficam "
                   "no 0. Os gêneros vão do que tem mais empréstimos para o que tem menos. Clique num ponto para ver "
                   "o livro; nas regiões com muitos pontos, arraste sobre o gráfico para dar zoom (clique duplo volta)."),
            dcc.Graph(id="distribuicao"),
        ]),
        dcc.Tab(label="Origem", children=[
            html.H3("De onde vêm os livros do acervo?"),
            html.P("Cada país é pintado pelo número de livros publicados lá: quanto mais escuro, mais livros. A escala "
                   "de cor é logarítmica (1, 10, 100...) porque poucos países concentram a maioria dos livros. Clique "
                   "num país para ver os livros."),
            dcc.Graph(id="mapa"),
        ]),
        dcc.Tab(label="Onde a oferta não acompanha a demanda?", children=[
            html.H3("Onde a oferta não acompanha a demanda?"),
            html.P("Cada ponto é um título: os registros com o mesmo título, como edições e volumes, foram somados. Quanto "
                   "mais à esquerda, menos exemplares; quanto mais alto, mais empréstimos por exemplar. O canto superior "
                   "esquerdo reúne os títulos muito emprestados e com poucas cópias. Os dois eixos são logarítmicos. "
                   f"Só aparecem os títulos com pelo menos {MINIMO_EMPRESTIMOS} empréstimos no recorte. Passe o "
                   "mouse sobre um ponto para ver o nome do título e clique para ver os livros dele na tabela."),
            dcc.Graph(id="oferta"),
        ]),
        dcc.Tab(label="Linha do tempo", children=[
            html.H3("Quantos livros de cada gênero foram publicados por ano?"),
            html.P("Cada linha é um gênero, e a altura mostra quantos livros dele foram publicados em cada ano. Arraste "
                   "sobre o gráfico para filtrar as outras abas e a tabela pelos anos na faixa destacada. Clique num "
                   "ponto para ver os livros daquele gênero e ano dentro do recorte. Para ver os anos anteriores a 1900, use "
                   "a opção de escala automática na barra do gráfico."),
            dcc.Graph(id="linha", config={"modeBarButtonsToRemove": ["lasso2d"]}),
        ]),
        dcc.Tab(label="Idade × demanda", children=[
            html.H3("Livros antigos ainda são usados?"),
            html.P("Cada ponto é um livro: quanto mais à direita, mais recente; quanto mais alto, mais emprestado. "
                   "Os empréstimos são o total acumulado, sem data, e o eixo é logarítmico. Livros com o mesmo ano e os "
                   "mesmos empréstimos aparecem lado a lado dentro do ano. Clique num ponto para ver o livro. Sem "
                   "recorte de anos, o gráfico abre em 1900. Use a escala automática para ver os mais antigos."),
            dcc.Graph(id="idade"),
        ]),
    ]),
    html.H3(id="titulo-tabela"),
    html.Button("Mostrar livros do recorte", id="limpar"),
    dash_table.DataTable(id="tabela", columns=[{"id": c, "name": n} for c, n in COLUNAS.items()],
                         page_size=15, sort_action="native", filter_action="native",
                         style_cell={"textAlign": "left", "whiteSpace": "normal", "height": "auto"}),
])


@app.callback(Output("periodo", "data"), Input("linha", "selectedData"), Input("limpar-anos", "n_clicks"),
              prevent_initial_call=True)
def selecionar_anos(selecao, _):
    """O intervalo arrastado na linha do tempo vira o filtro de anos."""
    if ctx.triggered_id == "limpar-anos":
        return None
    if not selecao or not selecao.get("range", {}).get("x"):
        return no_update
    esquerda, direita = sorted(selecao["range"]["x"])
    inicio, fim = max(ANO_MIN, math.ceil(esquerda)), min(ANO_MAX, math.floor(direita))
    return [inicio, fim] if inicio <= fim else no_update


@app.callback(Output("rotulo-periodo", "children"), Output("linha", "figure"), Output("distribuicao", "figure"),
              Output("mapa", "figure"), Output("oferta", "figure"), Output("idade", "figure"),
              Input("generos", "value"), Input("periodo", "data"))
def atualizar_graficos(generos, periodo):
    por_genero = filtrar_livros(livros, generos, None)
    escolhidos = filtrar_livros(por_genero, None, periodo)
    rotulo = f"Anos de publicação selecionados: {periodo[0]} a {periodo[1]}" if periodo else "Todos os anos de publicação"
    linha = grafico_linha(por_genero, periodo)  # mantém os outros anos visíveis para mudar o recorte
    if escolhidos.empty:
        mensagem = "Nenhum livro para os gêneros e anos selecionados."
        return rotulo, linha, *(grafico_vazio(mensagem, altura) for altura in (620, 520, 620, 520))
    return (rotulo, linha, grafico_distribuicao(escolhidos), grafico_mapa(escolhidos),
            grafico_oferta(escolhidos), grafico_idade(escolhidos, periodo))


@app.callback(Output("titulo-tabela", "children"), Output("tabela", "data"),
              Input("distribuicao", "clickData"), Input("mapa", "clickData"), Input("oferta", "clickData"),
              Input("linha", "clickData"), Input("idade", "clickData"),
              Input("limpar", "n_clicks"), Input("generos", "value"), Input("periodo", "data"))
def mostrar_livros(clique_distribuicao, clique_mapa, clique_oferta, clique_linha, clique_idade, _, generos, periodo):
    """Mostra na tabela os livros do último gráfico clicado."""
    escolhidos = filtrar_livros(livros, generos, periodo)
    texto = "Livros do recorte" if generos or periodo else "Todos os livros"
    cliques = {"distribuicao": clique_distribuicao, "mapa": clique_mapa, "oferta": clique_oferta,
               "linha": clique_linha, "idade": clique_idade}
    origem = ctx.triggered_id
    mudou_recorte = ctx.triggered_prop_ids.keys() & {"generos.value", "periodo.data", "limpar.n_clicks"}
    if origem in cliques and not mudou_recorte:
        clique = cliques[origem]
        if not clique or not clique.get("points"):
            return no_update, no_update
        ponto = clique["points"][0]
        if origem in ("distribuicao", "idade"):
            id_livro, texto = ponto["customdata"][:2]
            escolhidos = escolhidos[escolhidos["id"] == id_livro]
        elif origem == "mapa":
            escolhidos = escolhidos[escolhidos["pais_iso3"] == ponto["location"]]
            texto = f"Publicados em: {ponto['hovertext']}"
        elif origem == "oferta":
            chave, texto = ponto["customdata"][:2]
            escolhidos = escolhidos[escolhidos["chave_titulo"] == chave]
        elif origem == "linha":
            genero, ano = ponto["customdata"][0], int(ponto["x"])
            escolhidos = escolhidos[(escolhidos["genero"] == genero) & (escolhidos["ano"] == ano)]
            texto = f"{genero} em {ano}"
    escolhidos = escolhidos.sort_values("emprestimos", ascending=False)
    return f"{texto} ({len(escolhidos)} livro(s))", escolhidos[list(COLUNAS)].to_dict("records")


if __name__ == "__main__":
    app.run(debug=True)
