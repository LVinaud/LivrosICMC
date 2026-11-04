"""
Procura o país do primeiro autor de cada livro e gera dados/livros_autores.csv.

Baseado no notebook analise_nacionalidades/nacionalidade_autores.ipynb, de Bruno Figueiredo Lima:
a lógica e o paralelismo são os dele, só reorganizados num script.

Caminho de cada livro:
  1. ISBN do catálogo; se faltar, busca por título e autor (Open Library -> BrasilAPI -> Google Books).
  2. Primeiro autor do livro e seu identificador (Wikidata ou link da Wikipedia).
  3. País do autor (Wikidata -> DBpedia): cidadania ou nacionalidade declarada; senão, país de nascimento.

Não inventamos país a partir do nome, do idioma ou da editora: o que não for resolvido fica vazio, e a
coluna situacao diz o motivo. Nascimento é uma aproximação, não uma cidadania (veja a coluna criterio_pais).

Google Books é opcional: só é consultado com GOOGLE_BOOKS_API_KEY no ambiente.

Uso:
  python processamento/nacionalidade_autores.py             # todos os livros; salva o CSV
  python processamento/nacionalidade_autores.py --limite 5  # teste: só mostra na tela, não salva nada
"""
import argparse
import os
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.utils import parsedate_to_datetime
from threading import Lock, local
from urllib.parse import quote, unquote, urlparse

import pandas as pd
import pycountry
import requests

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
ENTRADA = os.path.join(PASTA, "livros_tratados.csv")
SAIDA = os.path.join(PASTA, "livros_autores.csv")
TRABALHADORES = 6  # livros processados ao mesmo tempo; a pausa por API continua valendo
SALVAR_A_CADA = 200  # livros; se a execução cair no meio, o que já foi feito não se perde
CHAVE_GOOGLE = os.getenv("GOOGLE_BOOKS_API_KEY", "")
USER_AGENT = "LivrosICMC/1.0 (https://github.com/LVinaud/LivrosICMC)"

# A pausa vale por API, compartilhada entre os trabalhadores.
# Open Library: pouco menos de 1 consulta/s; as outras fontes: até 2/s.
INTERVALOS = {"openlibrary.org": 1.1}
INTERVALO_PADRAO = 0.5
DBPEDIA = "http://dbpedia.org/"

proxima_consulta = {}
controle_consultas = Lock()
por_thread = local()


# ---------------------------------------- Consultas às APIs ----------------------------------------

def aguardar_api(dominio):
    """Libera uma consulta sem bloquear o uso das outras APIs."""
    while True:
        with controle_consultas:
            agora = time.monotonic()
            espera = proxima_consulta.get(dominio, 0) - agora
            if espera <= 0:
                proxima_consulta[dominio] = agora + INTERVALOS.get(dominio, INTERVALO_PADRAO)
                return
        time.sleep(espera)  # fora do lock: as outras APIs podem continuar


def segundos_de_espera(resposta):
    """Retry-After pode informar segundos ou uma data HTTP; sem ele, esperamos 60 segundos."""
    aviso = resposta.headers.get("Retry-After", "")
    try:
        return float(aviso)
    except ValueError:
        try:
            return parsedate_to_datetime(aviso).timestamp() - time.time()
        except (ValueError, TypeError, OverflowError):
            return 60


def consultar(url, parametros=None, cabecalhos=None):
    """Consulta JSON; se a API limitar o acesso (429), espera e tenta mais uma vez."""
    # Cada trabalhador reutiliza sua conexão, sem compartilhar uma Session
    if not hasattr(por_thread, "sessao"):
        por_thread.sessao = requests.Session()
        por_thread.sessao.headers["User-Agent"] = USER_AGENT
    dominio = urlparse(url).hostname
    for tentativa in range(2):
        aguardar_api(dominio)
        try:
            resposta = por_thread.sessao.get(url, params=parametros, headers=cabecalhos, timeout=20)
            if resposta.status_code == 429:
                liberar_em = time.monotonic() + max(1, segundos_de_espera(resposta))
                with controle_consultas:
                    proxima_consulta[dominio] = max(proxima_consulta.get(dominio, 0), liberar_em)
                if tentativa == 0:
                    print(f"{dominio}: limite de consultas; aguardando para tentar novamente.", flush=True)
                    continue
            resposta.raise_for_status()
            return resposta.json()
        except (requests.RequestException, ValueError) as erro:
            print(f"Consulta indisponível: {url.split('?')[0]} ({type(erro).__name__})", flush=True)
            return {}
    return {}


# ------------------------------------ Comparar nomes, títulos e ISBNs ------------------------------------

def limpar_nome(nome):
    nome = re.sub(r"\b\d{4}\s*[-–]\s*(?:\d{4})?|\bauthor\b|\bet\s+al\.?", "", nome, flags=re.I)
    return re.sub(r"\([^)]*\)", "", nome).strip(" .,")


def palavras(texto):
    """Palavras em minúsculas e sem acento."""
    texto = unicodedata.normalize("NFKD", texto.casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", texto)


def nomes_iguais(a, b):
    """Ignora acentos, datas e pontuação, mas não aceita uma simples semelhança de sobrenome."""
    x, y = palavras(limpar_nome(a)), palavras(limpar_nome(b))
    if not x or not y:
        return False
    if sorted(x) == sorted(y):
        return True
    # Exemplo aceito: Yuval N. Harari e Yuval Noah Harari
    if len(x) != len(y) or sum(t in y and len(t) > 1 for t in x) < 2:
        return False
    return all(u == v or (len(u) == 1 and v.startswith(u)) or (len(v) == 1 and u.startswith(v))
               for u, v in zip(x, y))


def isbn13(base):
    """Os 12 primeiros dígitos mais o dígito verificador."""
    soma = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(base))
    return base + str(-soma % 10)


def validar_isbn(texto):
    """Confere os dígitos e converte ISBN-10 para ISBN-13; inválido -> ''."""
    numero = re.sub(r"[\s\-‐‑–—]", "", texto.upper())
    if re.fullmatch(r"[0-9]{9}[0-9X]", numero):
        soma = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(numero))
        return isbn13("978" + numero[:9]) if soma % 11 == 0 else ""
    if re.fullmatch(r"(978|979)[0-9]{10}", numero) and not numero.startswith("9790"):
        return numero if isbn13(numero[:12]) == numero else ""
    return ""


def titulos_iguais(a, b):
    ignorar = {"a", "o", "de", "da", "do", "e", "the", "of", "and"}
    x = [t for t in palavras(a) if t not in ignorar]
    y = [t for t in palavras(b) if t not in ignorar]
    if not x or not y:
        return False
    if x == y:
        return True
    # Alguns catálogos juntam título e subtítulo sem pontuação
    if min(len(x), len(y)) < 2:
        return False
    parecidos = 2 * len(set(x) & set(y)) / (len(set(x)) + len(set(y))) >= 0.85
    return x[:len(y)] == y or y[:len(x)] == x or parecidos


# ---------------------------------------- 1. Encontrar o livro ----------------------------------------

def buscar_openlibrary(isbn="", titulo="", autor=""):
    parametros = {"fields": "key,title,author_name,author_key,isbn", "limit": 20}
    if isbn:
        parametros["q"] = "isbn:" + isbn
    else:
        termos = [p for p in palavras(titulo) if p not in {"a", "o", "de", "da", "do", "e", "para", "the", "of"}]
        nomes = palavras(limpar_nome(autor))
        if not termos or not nomes:
            return {}
        autor_busca = nomes[0] + " " + nomes[-1] if len(nomes) > 1 else nomes[0]
        parametros.update(title=" ".join(termos[:5]), author=autor_busca)
    dados = consultar("https://openlibrary.org/search.json", parametros)

    encontrados = []
    for obra in dados.get("docs", []):
        nomes = obra.get("author_name", [])
        codigos = [validar_isbn(str(i)) for i in obra.get("isbn", [])]
        codigos = [i for i in codigos if i]
        if not nomes or not codigos or (isbn and isbn not in codigos):
            continue
        if not isbn and not (titulos_iguais(titulo, obra["title"]) and nomes_iguais(autor, nomes[0])):
            continue
        # Uma pessoa pode ter registros duplicados na Open Library
        ids = [id_autor for id_autor, nome in zip(obra.get("author_key", []), nomes) if nomes_iguais(nome, nomes[0])]
        encontrados.append(dict(isbn=isbn or codigos[0], titulo=obra["title"], autor=limpar_nome(nomes[0]),
                                ids_openlibrary=ids, fonte_livro="Open Library"))
    if not encontrados:
        return {}
    primeiro = encontrados[0]
    # Une registros duplicados do primeiro autor, sem incluir os coautores
    for outro in encontrados[1:]:
        if nomes_iguais(primeiro["autor"], outro["autor"]):
            primeiro["ids_openlibrary"].extend(outro["ids_openlibrary"])
    return primeiro


def buscar_google(isbn="", titulo="", autor=""):
    if not CHAVE_GOOGLE:
        return {}  # fonte opcional: sem chave, não consulta
    busca = "isbn:" + isbn if isbn else titulo + " " + autor
    dados = consultar("https://www.googleapis.com/books/v1/volumes", {"q": busca, "maxResults": 10},
                      {"X-Goog-Api-Key": CHAVE_GOOGLE})
    for item in dados.get("items", []):
        livro = item.get("volumeInfo", {})
        nomes = livro.get("authors", [])
        codigos = [validar_isbn(i["identifier"]) for i in livro.get("industryIdentifiers", [])]
        codigos = [i for i in codigos if i]
        if not nomes or not codigos or (isbn and isbn not in codigos):
            continue
        if not isbn and not (titulos_iguais(titulo, livro["title"]) and nomes_iguais(autor, nomes[0])):
            continue
        return dict(isbn=isbn or codigos[0], titulo=livro["title"], autor=limpar_nome(nomes[0]),
                    ids_openlibrary=[], fonte_livro="Google Books")
    return {}


def buscar_brasilapi(isbn):
    if not isbn.startswith(("97885", "97865")):
        return {}  # provedores nacionais: grupos brasileiros 85 e 65
    dados = consultar(f"https://brasilapi.com.br/api/isbn/v1/{isbn}")
    if validar_isbn(str(dados.get("isbn", ""))) == isbn and dados.get("authors"):
        return dict(isbn=isbn, titulo=dados.get("title", ""), autor=limpar_nome(dados["authors"][0]),
                    ids_openlibrary=[], fonte_livro="BrasilAPI/" + dados.get("provider", ""))
    return {}


def encontrar_livro(linha):
    """Retorna (dados do livro, origem do ISBN)."""
    codigos = list(dict.fromkeys(validar_isbn(i) for i in linha["isbn"].split("|")))
    for isbn in filter(None, codigos):
        livro = buscar_openlibrary(isbn) or buscar_brasilapi(isbn) or buscar_google(isbn)
        if livro:
            return livro, "catalogo"
    # Também ajuda quando o catálogo tem ISBN, mas nenhuma API o encontrou
    autor = linha["autores"].split("|")[0].split(";")[0].strip()
    livro = buscar_openlibrary(titulo=linha["titulo"], autor=autor) or buscar_google(titulo=linha["titulo"], autor=autor)
    return livro, "busca_titulo_edicao_nao_confirmada" if livro else ""


# ---------------------------------------- 2. Identificar o autor ----------------------------------------

def identificar_autor(livro):
    """Retorna (ID Wikidata, link da Wikipedia, erro). IDs de pessoas diferentes ficam para revisão."""
    ids = livro["ids_openlibrary"][:]
    qids, links = set(), set()
    for tentativa in range(2):
        for id_autor in dict.fromkeys(ids):
            dados = consultar(f"https://openlibrary.org/authors/{id_autor}.json")
            if not nomes_iguais(livro["autor"], dados.get("name", "")):
                continue
            qid = (dados.get("remote_ids") or {}).get("wikidata") or []
            qids.update(q for q in ([qid] if isinstance(qid, str) else qid) if re.fullmatch(r"Q[0-9]+", q))
            if dados.get("wikipedia"):
                links.add(dados["wikipedia"])
            links.update(link.get("url", "") for link in (dados.get("links") or [])
                         if urlparse(link.get("url", "")).hostname == "en.wikipedia.org")
        if qids or links or tentativa == 1:
            break
        # Registro incompleto: tenta o mesmo livro por título + autor na Open Library
        outro = buscar_openlibrary(titulo=livro["titulo"], autor=livro["autor"])
        ids = [id_autor for id_autor in outro.get("ids_openlibrary", []) if id_autor not in ids]
    if len(qids) > 1:
        return "", "", "autor_ambiguo"
    link = next(iter(links)) if len(links) == 1 else ""
    return next(iter(qids), ""), link, ""


# ---------------------------------------- 3. Procurar o país ----------------------------------------

def entidade_wikidata(qid):
    dados = consultar(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")
    entidades = list(dados.get("entities", {}).values())
    return entidades[0] if entidades else {}


def valores_wikidata(dados, propriedade):
    return [d["mainsnak"]["datavalue"]["value"] for d in dados.get("claims", {}).get(propriedade, [])
            if d.get("rank") != "deprecated" and d.get("mainsnak", {}).get("snaktype") == "value"]


def rotulo(dados):
    for idioma in ["pt", "en"]:
        if idioma in dados.get("labels", {}):
            return dados["labels"][idioma]["value"]
    return ""


def pais_wikidata(qid, dados=None):
    dados = entidade_wikidata(qid) if dados is None else dados
    if not rotulo(dados):
        return None
    iso = next(iter(valores_wikidata(dados, "P298")), "")
    if valores_wikidata(dados, "P576") or not pycountry.countries.get(alpha_3=iso):
        iso = ""  # não converte um Estado histórico em um país atual
    return dict(pais=rotulo(dados), iso3=iso)


def dados_dbpedia(uri):
    if not uri.startswith(DBPEDIA + "resource/"):
        return {}
    nome = unquote(uri.split("/resource/")[1])
    return consultar("https://dbpedia.org/data/" + quote(nome, safe="") + ".json").get(uri, {})


def valores_dbpedia(dados, propriedade):
    return [v["value"] for v in dados.get(DBPEDIA + "ontology/" + propriedade, []) if v.get("type") == "uri"]


def pais_dbpedia(uri, dados=None):
    dados = dados_dbpedia(uri) if dados is None else dados
    tipos = [v["value"] for v in dados.get("http://www.w3.org/1999/02/22-rdf-syntax-ns#type", [])]
    if DBPEDIA + "ontology/Country" not in tipos:
        return None
    nome = unquote(uri.rsplit("/", 1)[-1]).replace("_", " ")
    try:
        iso = pycountry.countries.lookup(nome).alpha_3
    except LookupError:
        iso = ""
    if any("Former" in t or "Historical" in t for t in tipos):
        iso = ""
    return dict(pais=nome, iso3=iso)


def encontrar_pais(autor, qid, wikipedia, autor_catalogo):
    """Retorna (lista de países, critério, fonte), nesta prioridade: cidadania ou nacionalidade, depois nascimento."""
    pessoa = entidade_wikidata(qid) if qid else {}
    if pessoa:
        # Antes de usar o Wikidata, confere o nome, o tipo "ser humano" e o ano de nascimento do catálogo
        nomes = [v["value"] for v in pessoa.get("labels", {}).values()]
        nomes += [v["value"] for lista in pessoa.get("aliases", {}).values() for v in lista]
        humano = any(v.get("id") == "Q5" for v in valores_wikidata(pessoa, "P31"))
        if not humano or not any(nomes_iguais(autor, nome) for nome in nomes):
            return [], "autor_nao_confirmado", ""
        ano = re.search(r"\b(\d{4})\s*[-–]", autor_catalogo) if nomes_iguais(autor, autor_catalogo) else None
        datas = valores_wikidata(pessoa, "P569")
        if ano and datas and not any(d["time"].startswith("+" + ano.group(1)) for d in datas):
            return [], "nascimento_divergente", ""
        cidadanias = valores_wikidata(pessoa, "P27")
        if cidadanias:
            paises = []
            for cidadania in cidadanias:
                pais = pais_wikidata(cidadania["id"])
                if pais:
                    paises.append(pais)
            return paises, "cidadania", "Wikidata"
        titulo_wiki = pessoa.get("sitelinks", {}).get("enwiki", {}).get("title", "")
        if titulo_wiki:
            wikipedia = "https://en.wikipedia.org/wiki/" + titulo_wiki

    # DBpedia reaproveita o link explícito para a página do autor na Wikipedia
    uri = ""
    if urlparse(wikipedia).hostname == "en.wikipedia.org" and "/wiki/" in wikipedia:
        uri = DBPEDIA + "resource/" + unquote(wikipedia.split("/wiki/")[1]).replace(" ", "_")
    alternativa = dados_dbpedia(uri) if uri else {}
    for propriedade in ["citizenship", "nationality"]:
        paises = []
        for uri_pais in valores_dbpedia(alternativa, propriedade):
            pais = pais_dbpedia(uri_pais)
            if pais:
                paises.append(pais)
        if paises:
            criterio = "cidadania" if propriedade == "citizenship" else "nacionalidade_declarada"
            return paises, criterio, "DBpedia"

    # Sem cidadania nem nacionalidade: o próximo recurso é o nascimento
    paises = []
    for local in valores_wikidata(pessoa, "P19"):
        lugar = entidade_wikidata(local["id"])
        if valores_wikidata(lugar, "P298"):
            paises.append(pais_wikidata(local["id"], lugar))
        else:
            paises += [pais_wikidata(p["id"]) for p in valores_wikidata(lugar, "P17")]
    if any(paises):
        return [p for p in paises if p], "pais_nascimento", "Wikidata"
    for local in valores_dbpedia(alternativa, "birthPlace"):
        lugar = dados_dbpedia(local)
        direto = pais_dbpedia(local, lugar)
        paises += [direto] if direto else [pais_dbpedia(u) for u in valores_dbpedia(lugar, "country")]
    if any(paises):
        return [p for p in paises if p], "pais_nascimento", "DBpedia"
    return [], "", ""


# ---------------------------------------- Juntar tudo ----------------------------------------

def resultado_vazio(linha, situacao="livro_ou_isbn_nao_encontrado"):
    return dict(id=linha["id"], titulo=linha["titulo"], isbn="", origem_isbn="",
                autor_catalogo=linha["autores"].split("|")[0].split(";")[0].strip(), primeiro_autor="", autor_id="",
                pais="", pais_iso3="", criterio_pais="", fonte_pais="", fonte_livro="", situacao=situacao)


def analisar_livro(linha):
    """Uma linha de saída para cada livro."""
    resultado = resultado_vazio(linha)
    livro, origem = encontrar_livro(linha)
    if not livro:
        return resultado
    resultado.update(isbn=livro["isbn"], origem_isbn=origem, primeiro_autor=livro["autor"],
                     fonte_livro=livro["fonte_livro"])
    qid, wikipedia, erro = identificar_autor(livro)
    resultado["autor_id"] = qid or wikipedia
    if erro or not (qid or wikipedia):
        resultado["situacao"] = erro or "autor_sem_identificador"
        return resultado

    paises, criterio, fonte = encontrar_pais(livro["autor"], qid, wikipedia, resultado["autor_catalogo"])
    # Remove repetições sem descartar autores com mais de um país
    paises_unicos = []
    for pais in paises:
        if pais not in paises_unicos:
            paises_unicos.append(pais)
    if paises_unicos:
        situacao = "encontrado"
    elif criterio in {"autor_nao_confirmado", "nascimento_divergente"}:
        situacao = criterio
    else:
        situacao = "pais_nao_encontrado"
    resultado.update(pais=" | ".join(p["pais"] for p in paises_unicos),
                     pais_iso3=" | ".join(p["iso3"] for p in paises_unicos),
                     criterio_pais=criterio, fonte_pais=fonte, situacao=situacao)
    return resultado


def salvar(resultados):
    """Grava os livros já concluídos, na ordem do catálogo, e só troca o arquivo no fim da escrita."""
    temporario = SAIDA + ".tmp"
    pd.DataFrame([r for r in resultados if r]).to_csv(temporario, index=False)
    os.replace(temporario, SAIDA)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limite", type=int, help="testa só os primeiros livros, sem salvar")
    parser.add_argument("--trabalhadores", type=int, default=TRABALHADORES, help="livros ao mesmo tempo (padrão: 6)")
    args = parser.parse_args()

    teste = args.limite is not None
    livros = pd.read_csv(ENTRADA, dtype=str, keep_default_na=False)
    linhas = (livros.head(args.limite) if teste else livros).to_dict("records")
    print(f"{len(linhas)} livros para analisar; Google Books: {'sim' if CHAVE_GOOGLE else 'não (sem chave)'}.", flush=True)

    inicio = time.perf_counter()
    resultados = [None] * len(linhas)
    with ThreadPoolExecutor(max_workers=args.trabalhadores) as executor:
        tarefas = {executor.submit(analisar_livro, linha): i for i, linha in enumerate(linhas)}
        for concluidos, tarefa in enumerate(as_completed(tarefas), 1):
            i = tarefas[tarefa]
            try:
                resultados[i] = tarefa.result()
            except Exception as erro:  # um registro inesperado não pode derrubar horas de consultas
                print(f"Erro em {linhas[i]['id']}: {type(erro).__name__}: {erro}", flush=True)
                resultados[i] = resultado_vazio(linhas[i], "erro_inesperado")
            print(f"{concluidos}/{len(linhas)} concluídos: {linhas[i]['titulo'][:65]}", flush=True)
            if not teste and concluidos % SALVAR_A_CADA == 0:
                salvar(resultados)

    duracao = time.perf_counter() - inicio
    print(f"Tempo total: {duracao:.1f} segundos ({duracao / len(linhas):.1f} s por livro).")
    resultado = pd.DataFrame(resultados)
    print("Registros por situação:")
    print(resultado["situacao"].value_counts().to_string())
    com_pais = (resultado["pais"] != "").sum()
    print(f"Registros com país: {com_pais} de {len(resultado)} ({com_pais / len(resultado):.1%})")

    if teste:
        print(resultado[["titulo", "primeiro_autor", "pais", "criterio_pais", "situacao"]].to_string())
        print("Execução de teste: resultado apenas na tela, sem sobrescrever o CSV completo.")
    else:
        salvar(resultados)
        print("Salvo em dados/livros_autores.csv")


if __name__ == "__main__":
    main()
