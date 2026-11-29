"""Inicia o Dash e coordena as interações entre gráficos, filtros e tabela.

Execute com python visualizacoes/app.py e abra http://127.0.0.1:8050.
"""

import math

from dash import Dash, Input, Output, ctx, no_update

if __package__:
    from . import graficos
    from .dados import ANO_MAX, ANO_MIN, TODOS_OS_ANOS, filtrar_livros, livros
    from .layout import COLUNAS, layout
else:
    import graficos
    from dados import ANO_MAX, ANO_MIN, TODOS_OS_ANOS, filtrar_livros, livros
    from layout import COLUNAS, layout

GRAFICOS = {
    "distribuicao": (graficos.grafico_distribuicao, 620),
    "mapa": (graficos.grafico_mapa, 520),
    "oferta": (graficos.grafico_oferta, 620),
    "linha": (graficos.grafico_linha, 460),
    "idade": (graficos.grafico_idade, 540),
}

app = Dash(__name__, title="Livros do ICMC")
app.layout = layout


@app.callback([Output(f"anos-{grafico}", "value") for grafico in GRAFICOS],
              Input("linha", "selectedData"), [Input(f"limpar-anos-{grafico}", "n_clicks") for grafico in GRAFICOS],
              prevent_initial_call=True)
def selecionar_anos(selecao, *_):
    """O arraste liga os recortes por ano; o botão limpa apenas o recorte da própria aba."""
    origem = ctx.triggered_id
    if origem != "linha":
        return [TODOS_OS_ANOS if origem == f"limpar-anos-{grafico}" else no_update for grafico in GRAFICOS]
    if not selecao or not selecao.get("range", {}).get("x"):
        return no_update
    esquerda, direita = sorted(selecao["range"]["x"])
    inicio, fim = max(ANO_MIN, math.ceil(esquerda)), min(ANO_MAX, math.floor(direita))
    return [[inicio, fim] for _ in GRAFICOS] if inicio <= fim else no_update


def registrar_grafico(grafico, desenhar, altura):
    @app.callback(Output(f"rotulo-{grafico}", "children"), Output(grafico, "figure"),
                  Input(f"generos-{grafico}", "value"), Input(f"anos-{grafico}", "value"))
    def atualizar_grafico(generos, periodo):
        rotulo = f"Anos de publicação: {periodo[0]} a {periodo[1]}"
        if grafico == "linha":
            # Mantém os outros anos visíveis para que seja possível arrastar uma nova faixa.
            por_genero = filtrar_livros(livros, generos, None)
            destaque = periodo if periodo != TODOS_OS_ANOS else None
            return rotulo, desenhar(por_genero, destaque)
        escolhidos = filtrar_livros(livros, generos, periodo)
        if escolhidos.empty:
            return rotulo, graficos.grafico_vazio("Nenhum livro para os gêneros e anos selecionados.", altura)
        return rotulo, desenhar(escolhidos)


for nome, (desenhar, altura) in GRAFICOS.items():
    registrar_grafico(nome, desenhar, altura)


def livros_do_ponto(tabela, aba, ponto):
    """Converte o ponto clicado em um recorte da tabela e seu título."""
    if aba == "distribuicao":
        id_livro, titulo = ponto["customdata"][:2]
        return tabela[tabela["id"] == id_livro], titulo
    if aba == "mapa":
        return tabela[tabela["pais_iso3"] == ponto["location"]], f"Publicados em: {ponto['hovertext']}"
    if aba == "oferta":
        chave, titulo = ponto["customdata"][:2]
        return tabela[tabela["chave_titulo"] == chave], titulo
    if aba == "linha":
        genero, ano = ponto["customdata"][0], int(ponto["x"])
        return tabela[(tabela["genero"] == genero) & (tabela["ano"] == ano)], f"{genero} em {ano}"

    decada, faixa = int(ponto["x"]), ponto["y"]
    return tabela[(tabela["decada"] == decada) & (tabela["faixa"] == faixa)], f"Década de {decada} · {faixa} empréstimos"


@app.callback(
    Output("titulo-tabela", "children"), Output("tabela", "data"),
    inputs=dict(
        aba=Input("abas", "value"), _limpar=Input("limpar", "n_clicks"),
        cliques={grafico: Input(grafico, "clickData") for grafico in GRAFICOS},
        generos_por_aba={grafico: Input(f"generos-{grafico}", "value") for grafico in GRAFICOS},
        anos_por_aba={grafico: Input(f"anos-{grafico}", "value") for grafico in GRAFICOS},
    ),
)
def mostrar_livros(aba, _limpar, cliques, generos_por_aba, anos_por_aba):
    """Mostra na tabela os livros do recorte ou do ponto clicado na aba aberta."""
    generos, periodo = generos_por_aba[aba], anos_por_aba[aba]
    escolhidos = filtrar_livros(livros, generos, periodo)
    texto = "Livros do recorte" if generos or periodo != TODOS_OS_ANOS else "Todos os livros"
    mudancas = ctx.triggered_prop_ids.keys()
    mudou_recorte = mudancas & {"abas.value", "limpar.n_clicks", f"generos-{aba}.value", f"anos-{aba}.value"}
    if mudancas and not mudou_recorte:
        # Um clique anterior deixa de valer quando o usuário muda o recorte.
        clique = cliques[aba]
        if f"{aba}.clickData" not in mudancas or not clique or not clique.get("points"):
            return no_update, no_update
        escolhidos, texto = livros_do_ponto(escolhidos, aba, clique["points"][0])
    escolhidos = escolhidos.sort_values("emprestimos", ascending=False)
    return f"{texto} ({len(escolhidos)} livro(s))", escolhidos[list(COLUNAS)].to_dict("records")


if __name__ == "__main__":
    app.run(debug=True)
