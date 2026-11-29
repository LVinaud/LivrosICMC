"""Figuras do Plotly para as cinco abas."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

if __package__:
    from .dados import FAIXAS, ORDEM_GENEROS, TODOS_OS_ANOS
else:
    from dados import FAIXAS, ORDEM_GENEROS, TODOS_OS_ANOS

MINIMO_EMPRESTIMOS = 50

# Cada gênero tem uma cor e um marcador próprios.
CORES = {"Computação": "#2a78d6", "Matemática": "#eb6834", "Educação": "#1baf7a", "Literatura": "#eda100",
         "História e biografias": "#e87ba4", "Estatística": "#008300", "Outros": "#a3a29c"}
MARCADORES = {"Computação": "circle", "Matemática": "diamond", "Educação": "square", "Literatura": "x",
              "História e biografias": "cross", "Estatística": "triangle-up", "Outros": "star"}

MARCAS = [0, 1, 5, 10, 50, 100, 500, 1000, 5000]
MARCAS_LOG = [np.log10(m + 1) for m in MARCAS]


def grafico_vazio(mensagem, altura):
    figura = go.Figure()
    figura.add_annotation(text=mensagem, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    figura.update_xaxes(visible=False)
    figura.update_yaxes(visible=False)
    figura.update_layout(height=altura, plot_bgcolor="white")
    return figura


def grafico_distribuicao(tabela):
    figura = px.scatter(tabela, x="emprestimos_log", y="posicao", color="genero", symbol="genero",
                        custom_data=["id", "titulo", "ano", "emprestimos", "genero", "exemplares"],
                        color_discrete_map=CORES, symbol_map=MARCADORES, category_orders={"genero": list(CORES)},
                        labels={"emprestimos_log": "Empréstimos", "posicao": "", "genero": "Gênero"})
    # Sem contorno: com milhares de pontos, um contorno branco apaga as regiões densas
    figura.update_traces(marker=dict(size=7, opacity=0.75, line=dict(width=0)),
                         hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[4]} · %{customdata[2]}<br>"
                                       "%{customdata[3]} empréstimos · %{customdata[5]} exemplar(es)<extra></extra>")
    figura.update_xaxes(tickvals=MARCAS_LOG, ticktext=MARCAS)
    figura.update_yaxes(tickvals=list(range(len(ORDEM_GENEROS))), ticktext=ORDEM_GENEROS,
                        range=[len(ORDEM_GENEROS) - 0.5, -0.5], showgrid=False, zeroline=False)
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
    inicio, fim = periodo
    anos = range(inicio, fim + 1)
    por_ano = (tabela.groupby(["ano", "genero"]).size().unstack(fill_value=0).reindex(anos, fill_value=0)
               .stack().reset_index(name="livros"))
    figura = px.line(por_ano, x="ano", y="livros", color="genero", symbol="genero", markers=True,
                     custom_data=["genero"], color_discrete_map=CORES, symbol_map=MARCADORES,
                     category_orders={"genero": list(CORES)},
                     labels={"ano": "Ano de publicação", "livros": "Livros", "genero": "Gênero"})
    figura.update_xaxes(range=[inicio - 0.5, fim + 0.5])
    figura.update_layout(height=460, hovermode="closest", dragmode="select", selectdirection="h",
                         uirevision=str(periodo), selectionrevision=str(periodo))
    if periodo != TODOS_OS_ANOS:
        figura.add_vrect(x0=inicio - 0.5, x1=fim + 0.5, fillcolor=CORES["Computação"],
                         opacity=0.12, line_width=0, layer="below")
    return figura


def grafico_idade(tabela):
    """Percentual de livros de cada década em cada faixa de empréstimos."""
    if tabela.empty:
        return grafico_vazio("Nenhum livro para os gêneros e anos selecionados.", 540)

    contagens = pd.crosstab(tabela["decada"], tabela["faixa"]).reindex(columns=FAIXAS, fill_value=0)
    percentuais = contagens.div(contagens.sum(axis=1), axis=0)
    # A escala logarítmica dá mais contraste aos percentuais baixos sem alterar os valores no hover.
    cores = np.log1p(1000 * percentuais.T.to_numpy())
    marcas = [0, 0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 1]
    figura = go.Figure(go.Heatmap(
        x=contagens.index.astype(str).tolist(), y=FAIXAS, z=cores.tolist(),
        customdata=np.stack([contagens.T.to_numpy(), percentuais.T.to_numpy()], axis=-1).tolist(),
        zmin=0, zmax=np.log1p(1000), xgap=2, ygap=2,
        colorscale=[(0, "#f1f1f1"), (0.0001, "#c5ddf4"), (0.5, "#4389cd"), (1, "#0d366b")],
        colorbar=dict(title="Livros", tickvals=np.log1p(1000 * np.array(marcas)).tolist(),
                      ticktext=["0%", "0,1%", "0,5%", "1%", "5%", "10%", "25%", "50%", "100%"]),
        hovertemplate="<b>Década de %{x}</b><br>Faixa: %{y}<br>"
                      "%{customdata[0]:.0f} livros · %{customdata[1]:.2%}<extra></extra>",
    ))
    figura.update_yaxes(title="Empréstimos acumulados", type="category")
    figura.update_xaxes(title="Década de publicação", type="category", tickangle=-45)
    figura.update_layout(height=540)
    return figura
