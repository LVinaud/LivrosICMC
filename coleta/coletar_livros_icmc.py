"""Coleta os livros da Biblioteca do ICMC na Busca Integrada da USP e gera dados/livros_icmc.csv.
Uso: python coletar_livros_icmc.py 2015 2016 (sem os anos, coleta o catálogo inteiro)."""
import csv
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import requests

BASE = "https://www.buscaintegrada.usp.br/primo_library/libweb/action/"
PAUSA = 0.5  # segundos entre as requisições
LIMITE = 490  # o site só pagina até ~490 resultados; por isso a busca é feita ano a ano
MAX_FALTANDO = 5  # o site às vezes repete um livro em duas páginas, e outro fica de fora
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
PASTA_XML = os.path.join(PASTA, "pnx")  # XMLs já baixados, reaproveitados nas próximas execuções
SAIDA = os.path.join(PASTA, "livros_icmc.csv")
NS = {"p": "http://www.exlibrisgroup.com/xsd/primo/primo_nm_bib"}
USER_AGENT = "Projeto academico SCC0252 Visualizacao Computacional ICMC-USP"


def nova_sessao():
    sessao = requests.Session()
    sessao.headers["User-Agent"] = USER_AGENT
    return sessao


def requisitar(acao, parametros, sessao):
    """Faz uma requisição ao site, com uma pausa antes; se der erro, espera e tenta mais uma vez."""
    time.sleep(PAUSA)
    try:
        resposta = sessao.get(BASE + acao, params=parametros, timeout=60)
        resposta.raise_for_status()
    except requests.RequestException as erro:
        print(f"{acao}: {erro}; tentando novamente.", flush=True)
        time.sleep(5)
        resposta = sessao.get(BASE + acao, params=parametros, timeout=60)
        resposta.raise_for_status()
    return resposta


def buscar_pagina(periodo, pagina, sessao):
    """Uma página (10 livros) da busca pelos livros do ICMC no período, ex.: "[2015 TO 2015]".
    Retorna (total de resultados da busca, IDs dos livros da página). pagina = 0, 1, 2, ..."""
    if pagina == 0:
        navegacao = [("ct", "search")]
    else:  # o site avança uma página a partir do índice da página anterior
        navegacao = [("ct", "Next Page"), ("pag", "nxt"), ("indx", 10 * pagina - 9)]
    params = navegacao + [
        ("fn", "search"), ("vid", "USP"), ("tab", "default_tab"), ("mode", "Basic"), ("srt", "rank"),
        ("vl(freeText0)", "a"),  # a busca não aceita termo vazio; "a" é um termo bem genérico
        ("fctN", "facet_library"), ("fctV", "ICMC"),
        ("fctN", "facet_rtype"), ("fctV", "books"),
        ("fctN", "facet_creationdate"), ("fctV", periodo),
    ]
    html = requisitar("search.do", params, sessao).text
    total = re.search(r"EXLResultsNumbers.*?<em>\s*([\d.,\s]+)\s*</em>", html, re.S).group(1)
    ids = list(dict.fromkeys(re.findall(r"\bdoc=([A-Za-z0-9_-]+)", html)))
    return int(re.sub(r"\D", "", total)), ids


def buscar_ids(periodo):
    """Todos os IDs de livros de um período, percorrendo as páginas de resultado."""
    sessao = nova_sessao()  # o site guarda a navegação em cookies: uma sessão por período
    total, ids = buscar_pagina(periodo, 0, sessao)
    for pagina in range(1, (min(total, LIMITE) + 9) // 10):
        _, pagina_ids = buscar_pagina(periodo, pagina, sessao)
        ids += [doc for doc in pagina_ids if doc not in ids]
    if min(total, LIMITE) - len(ids) > MAX_FALTANDO:
        raise ValueError(f"{periodo}: esperados {min(total, LIMITE)} IDs, recebidos {len(ids)}")
    print(f"{periodo}: {len(ids)} IDs coletados de {total} resultados", flush=True)
    return ids


def baixar_xml(doc, sessao):
    """O XML completo de um registro: lê do cache ou baixa do site e guarda."""
    arquivo = os.path.join(PASTA_XML, doc + ".xml")
    if os.path.exists(arquivo):
        with open(arquivo, "rb") as f:
            return ET.fromstring(f.read())
    resposta = requisitar("display.do", {"doc": doc, "vid": "USP", "showPnx": "true"}, sessao)
    raiz = ET.fromstring(resposta.content)  # só guarda se for um XML válido
    with open(arquivo, "wb") as f:
        f.write(resposta.content)
    return raiz


def campo(raiz, caminho):
    """Lista com os textos de um campo do XML, ex.: campo(raiz, 'display/title')."""
    secao, nome = caminho.split("/")
    # re.sub remove o destaque <span class="searchword"> que o site insere em volta do termo buscado
    textos = [re.sub(r"<[^>]+>", "", "".join(e.itertext())).strip()
              for e in raiz.findall(f"p:{secao}/p:{nome}", NS)]
    return [texto for texto in textos if texto]


def texto(registro, caminho):
    """Os textos do campo juntos com " | " (alguns campos têm mais de um valor)."""
    return " | ".join(campo(registro, caminho))


def dados_do_icmc(registro):
    """Nº de chamada, exemplares e empréstimos na biblioteca do ICMC."""
    chamada, exemplares, emprestimos = "", 0, 0
    # Exemplo: $$IUSP$$LICMC$$2(68N15 S572 e.2)$$Savailable$$32$$41$$5N$$67
    # L = biblioteca, 2 = nº de chamada, 3 = nº de exemplares, 6 = nº de empréstimos
    for biblioteca in campo(registro, "display/availlibrary"):
        partes = {p[0]: p[1:] for p in biblioteca.split("$$") if p}  # "LICMC" -> partes["L"] = "ICMC"
        if partes.get("L") == "ICMC":
            exemplares += int(partes.get("3") or 0)
            emprestimos += int(partes.get("6") or 0)
            if chamada == "" or chamada.startswith("PROD"):  # PROD = produção intelectual do ICMC
                chamada = partes.get("2", "").strip("() ")
    return chamada, exemplares, emprestimos


def extrair(id_livro, registro):
    """Uma linha da tabela com os campos que interessam."""
    chamada, exemplares, emprestimos = dados_do_icmc(registro)
    return {
        "id": id_livro,
        "titulo": texto(registro, "display/title"),
        "autores": " | ".join(campo(registro, "display/creator") + campo(registro, "display/contributor")),
        "ano": texto(registro, "display/creationdate"),
        "editora": texto(registro, "addata/pub"),
        "local_publicacao": texto(registro, "addata/cop"),
        "codigo_pais_marc": texto(registro, "dedup/f8"),  # país de publicação, ex.: bl = Brasil
        "paginas": texto(registro, "display/format"),  # "438 p." (livro) ou "p. 303-346." (capítulo)
        "idioma": texto(registro, "display/language"),
        "assuntos": texto(registro, "search/subject"),
        "isbn": texto(registro, "search/isbn"),
        "chamada_icmc": chamada,
        "exemplares_icmc": exemplares,
        "emprestimos_icmc": emprestimos,
    }


def main():
    inicio = time.time()
    if len(sys.argv) == 3:
        periodos = [f"[{ano} TO {ano}]" for ano in range(int(sys.argv[1]), int(sys.argv[2]) + 1)]
    else:  # os livros anteriores a 1900 entram numa busca só
        periodos = ["[-999999999 TO 1899]"] + [f"[{ano} TO {ano}]" for ano in range(1900, time.localtime().tm_year + 1)]

    ids = []
    for periodo in periodos:
        ids += buscar_ids(periodo)
    ids = list(dict.fromkeys(ids))  # o mesmo livro pode aparecer em mais de um ano
    if not ids:
        print("Nenhum registro encontrado; o CSV anterior foi mantido.")
        return

    os.makedirs(PASTA_XML, exist_ok=True)
    sessao = nova_sessao()
    livros = []
    for i, doc in enumerate(ids, 1):
        livros.append(extrair(doc, baixar_xml(doc, sessao)))
        print(f"\rregistros processados: {i}/{len(ids)}", end="", flush=True)
    print()

    with open(SAIDA, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=livros[0].keys())
        escritor.writeheader()
        escritor.writerows(livros)
    print(f"{len(livros)} livros salvos em {os.path.abspath(SAIDA)}")
    print(f"Tempo total: {time.time() - inicio:.1f} segundos.")


if __name__ == "__main__":
    main()
