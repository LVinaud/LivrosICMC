"""Inicia o Dash e coordena as interações entre gráficos, filtros e tabela.

Execute com python visualizacoes/app.py e abra http://127.0.0.1:8050.
"""

import math
import threading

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


# O Plotly Express não é thread-safe: o arraste redesenha as cinco abas em paralelo e, sem a trava,
# figuras montadas ao mesmo tempo falham com "ValueError: Invalid value".
trava_plotly = threading.Lock()


@app.callback(Output("anos", "value"), Input("linha", "selectedData"), Input("linha", "relayoutData"),
              Input("limpar-anos", "n_clicks"), prevent_initial_call=True)
def selecionar_anos(selecao, relayout, _limpar):
    """O arraste na Linha do tempo define a faixa de anos de todas as abas; o reset do eixo volta a todos os anos."""
    if ctx.triggered_id == "limpar-anos":
        return TODOS_OS_ANOS
    # "Reset axes", "Autoscale" e o clique duplo pedem autorange no eixo x. O arraste também gera um
    # relayoutData (com a seleção desenhada), por isso só o autorange é tratado aqui.
    if "linha.relayoutData" in ctx.triggered_prop_ids and (relayout or {}).get("xaxis.autorange"):
        return TODOS_OS_ANOS
    if "linha.selectedData" not in ctx.triggered_prop_ids:
        return no_update
    if not selecao or not selecao.get("range", {}).get("x"):
        return no_update
    esquerda, direita = sorted(selecao["range"]["x"])
    inicio, fim = max(ANO_MIN, math.ceil(esquerda)), min(ANO_MAX, math.floor(direita))
    return [inicio, fim] if inicio <= fim else no_update


@app.callback(Output("rotulo-anos", "children"), Input("anos", "value"))
def mostrar_periodo(periodo):
    return f"Anos de publicação: {periodo[0]} a {periodo[1]}"


def registrar_grafico(grafico, desenhar, altura):
    @app.callback(Output(grafico, "figure"), Input("generos", "value"), Input("anos", "value"))
    def atualizar_grafico(generos, periodo):
        with trava_plotly:
            if grafico == "linha":
                # A linha do tempo mostra todos os anos e só destaca a faixa, para o arraste manter o contexto.
                return desenhar(filtrar_livros(livros, generos, None), periodo)
            escolhidos = filtrar_livros(livros, generos, periodo)
            if escolhidos.empty:
                return graficos.grafico_vazio("Nenhum livro para os gêneros e anos selecionados.", altura)
            return desenhar(escolhidos)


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
        generos=Input("generos", "value"), periodo=Input("anos", "value"),
    ),
)
def mostrar_livros(aba, _limpar, cliques, generos, periodo):
    """Mostra na tabela os livros do recorte ou do ponto clicado na aba aberta."""
    escolhidos = filtrar_livros(livros, generos, periodo)
    texto = "Livros do recorte" if generos or periodo != TODOS_OS_ANOS else "Todos os livros"
    mudancas = ctx.triggered_prop_ids.keys()
    mudou_recorte = mudancas & {"abas.value", "limpar.n_clicks", "generos.value", "anos.value"}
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
