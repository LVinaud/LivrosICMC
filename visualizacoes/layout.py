"""Abas, controles e tabela do aplicativo Dash."""

from dash import dash_table, dcc, html

if __package__:
    from .dados import ANO_MAX, ANO_MIN, MARCAS_ANOS, TODOS_OS_ANOS, livros
    from .graficos import CORES, MINIMO_EMPRESTIMOS
else:
    from dados import ANO_MAX, ANO_MIN, MARCAS_ANOS, TODOS_OS_ANOS, livros
    from graficos import CORES, MINIMO_EMPRESTIMOS

COLUNAS = {"titulo": "Título", "autores": "Autores", "ano": "Ano", "genero": "Gênero", "pais": "País",
           "idioma": "Idioma", "exemplares": "Exemplares", "emprestimos": "Empréstimos"}

# Um único conjunto de filtros vale para todas as abas, então o recorte se mantém ao trocar de aba.
filtros = html.Div(style={"margin": "12px 0 20px"}, children=[
    html.Label("Filtrar por gênero", htmlFor="generos"),
    dcc.Dropdown(id="generos", options=list(CORES), multi=True, placeholder="Todos os gêneros"),
    html.Div(style={"display": "flex", "alignItems": "center", "gap": "12px", "margin": "12px 0"}, children=[
        html.Strong(f"Anos de publicação: {ANO_MIN} a {ANO_MAX}", id="rotulo-anos"),
        html.Button("Limpar anos", id="limpar-anos"),
    ]),
    dcc.RangeSlider(id="anos", min=ANO_MIN, max=ANO_MAX, step=1, value=TODOS_OS_ANOS,
                    marks=MARCAS_ANOS, allowCross=False, tooltip={"placement": "bottom"}),
])


layout = html.Div(style={"fontFamily": "sans-serif", "maxWidth": "1200px", "margin": "auto"}, children=[
    html.H1("Livros da Biblioteca do ICMC"),
    html.P(f"{len(livros)} livros. Os filtros abaixo valem para todas as abas. Clique nos gráficos para ver os "
           "livros na tabela no fim da página."),
    filtros,
    dcc.Tabs(id="abas", value="distribuicao", children=[
        dcc.Tab(label="Empréstimos", value="distribuicao", children=[
            html.H3("Como os empréstimos se distribuem em cada gênero?"),
            html.P("Cada ponto é um livro, e quanto mais à direita, mais emprestado. A altura dentro da faixa do gênero "
                   "é sorteada, só para separar os pontos. A escala é logarítmica, e os livros sem empréstimo ficam "
                   "no 0. Os gêneros vão do que tem mais empréstimos para o que tem menos. Clique num ponto para ver "
                   "o livro; nas regiões com muitos pontos, arraste sobre o gráfico para dar zoom (clique duplo volta)."),
            dcc.Graph(id="distribuicao"),
        ]),
        dcc.Tab(label="Origem", value="mapa", children=[
            html.H3("De onde vêm os livros do acervo?"),
            html.P("Cada país é pintado pelo número de livros publicados lá: quanto mais escuro, mais livros. A escala "
                   "de cor é logarítmica (1, 10, 100...) porque poucos países concentram a maioria dos livros. Clique "
                   "num país para ver os livros."),
            dcc.Graph(id="mapa"),
        ]),
        dcc.Tab(label="Onde a oferta não acompanha a demanda?", value="oferta", children=[
            html.H3("Onde a oferta não acompanha a demanda?"),
            html.P("Cada ponto é um título: os registros com o mesmo título, como edições e volumes, foram somados. Quanto "
                   "mais à esquerda, menos exemplares; quanto mais alto, mais empréstimos por exemplar. O canto superior "
                   "esquerdo reúne os títulos muito emprestados e com poucas cópias. Os dois eixos são logarítmicos. "
                   f"Só aparecem os títulos com pelo menos {MINIMO_EMPRESTIMOS} empréstimos no recorte. Passe o "
                   "mouse sobre um ponto para ver o nome do título e clique para ver os livros dele na tabela."),
            dcc.Graph(id="oferta"),
        ]),
        dcc.Tab(label="Linha do tempo", value="linha", children=[
            html.H3("Quantos livros de cada gênero foram publicados por ano?"),
            html.P("Cada linha é um gênero, e a altura mostra quantos livros dele foram publicados em cada ano. Arraste "
                   "sobre o gráfico para aplicar a faixa de anos a todas as abas e dar zoom nela. Clique num "
                   "ponto para ver os livros daquele gênero e ano. O botão Reset axes, na barra do gráfico, volta a todos os anos."),
            dcc.Graph(id="linha", config={"modeBarButtonsToRemove": ["lasso2d"]}),
        ]),
        dcc.Tab(label="Idade × demanda", value="idade", children=[
            html.H3("Como os empréstimos acumulados variam por década de publicação?"),
            html.P("A cor mostra o percentual de livros de cada década na faixa de empréstimos. A escala logarítmica "
                   "realça percentuais pequenos, e cinza indica zero livros. Passe o mouse para ver a contagem ou "
                   "clique na célula para listar os livros na tabela."),
            dcc.Graph(id="idade"),
        ]),
    ]),
    html.H3(id="titulo-tabela"),
    html.Button("Mostrar livros do recorte", id="limpar"),
    dash_table.DataTable(id="tabela", columns=[{"id": c, "name": n} for c, n in COLUNAS.items()],
                         page_size=15, sort_action="native", filter_action="native",
                         style_cell={"textAlign": "left", "whiteSpace": "normal", "height": "auto"}),
])
