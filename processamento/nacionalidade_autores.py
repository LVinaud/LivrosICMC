"""Procura o país do primeiro autor de cada livro e gera dados/livros_autores.csv.
Baseado no notebook analise_nacionalidades/nacionalidade_autores.ipynb, de Bruno Figueiredo Lima."""
import os
import re
import sys
import time
import unicodedata

import pandas as pd
import pycountry
import requests

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados")
ENTRADA = os.path.join(PASTA, "livros_tratados.csv")
SAIDA = os.path.join(PASTA, "livros_autores.csv")
SALVAR_A_CADA = 200  # livros; se a execução cair no meio, o que já foi feito não se perde
CABECALHOS = {"User-Agent": "LivrosICMC/1.0 (https://github.com/LVinaud/LivrosICMC)"}


def consultar(url, parametros=None):
    """Consulta uma API e devolve o JSON; se falhar, devolve {}."""
    time.sleep(1.1 if "openlibrary" in url else 0.5)  # a Open Library pede menos de 1 consulta por segundo
    try:
        resposta = requests.get(url, params=parametros, headers=CABECALHOS, timeout=20)
        if resposta.status_code == 429:  # limite de consultas: espera um minuto e tenta de novo
            time.sleep(60)
            resposta = requests.get(url, params=parametros, headers=CABECALHOS, timeout=20)
        resposta.raise_for_status()
        return resposta.json()
    except (requests.RequestException, ValueError) as erro:
        print(f"Consulta indisponível: {url} ({type(erro).__name__})", flush=True)
        return {}


# Comparar nomes, títulos e ISBNs

def limpar_nome(nome):
    """Tira datas, parênteses e pontuação das pontas: "Silva, João, 1950-" -> "Silva, João"."""
    nome = re.sub(r"\b\d{4}\s*[-–]\s*(?:\d{4})?|\bauthor\b|\bet\s+al\.?", "", nome, flags=re.I)
    return re.sub(r"\([^)]*\)", "", nome).strip(" .,")


def palavras(texto):
    """Palavras em minúsculas e sem acento."""
    texto = unicodedata.normalize("NFKD", texto.casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", texto)


def nomes_iguais(a, b):
    """Ignora acentos, datas e pontuação, mas não aceita só o sobrenome parecido."""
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


def titulos_iguais(a, b):
    """Títulos iguais, um começando pelo outro (subtítulo) ou com 85% das palavras em comum."""
    ignorar = {"a", "o", "de", "da", "do", "e", "the", "of", "and"}
    x = [t for t in palavras(a) if t not in ignorar]
    y = [t for t in palavras(b) if t not in ignorar]
    if not x or not y:
        return False
    if x == y:
        return True
    if min(len(x), len(y)) < 2:
        return False
    parecidos = 2 * len(set(x) & set(y)) / (len(set(x)) + len(set(y))) >= 0.85
    return x[:len(y)] == y or y[:len(x)] == x or parecidos


def isbn13(base):
    """Os 12 primeiros dígitos mais o dígito verificador."""
    soma = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(base))
    return base + str(-soma % 10)


def validar_isbn(texto):
    """Confere o dígito verificador e converte ISBN-10 para ISBN-13; inválido -> ''."""
    numero = texto.upper().replace("-", "").replace(" ", "")
    if re.fullmatch(r"[0-9]{9}[0-9X]", numero):
        soma = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(numero))
        return isbn13("978" + numero[:9]) if soma % 11 == 0 else ""
    if re.fullmatch(r"97[89][0-9]{10}", numero) and isbn13(numero[:12]) == numero:
        return numero
    return ""


# 1. Encontrar o livro

def buscar_openlibrary(isbn="", titulo="", autor=""):
    """Busca por ISBN ou por título e autor; devolve o livro com os IDs do primeiro autor."""
    parametros = {"fields": "title,author_name,author_key,isbn", "limit": 20}
    if isbn:
        parametros["q"] = "isbn:" + isbn
    else:
        termos = [p for p in palavras(titulo) if p not in {"a", "o", "de", "da", "do", "e", "para", "the", "of"}]
        nomes = palavras(limpar_nome(autor))
        if not termos or not nomes:
            return {}
        parametros["title"] = " ".join(termos[:5])
        parametros["author"] = nomes[0] + " " + nomes[-1] if len(nomes) > 1 else nomes[0]

    encontrados = []
    for obra in consultar("https://openlibrary.org/search.json", parametros).get("docs", []):
        nomes = obra.get("author_name", [])
        codigos = [c for c in map(validar_isbn, obra.get("isbn", [])) if c]
        if not nomes or not codigos or (isbn and isbn not in codigos):
            continue
        if not isbn and not (titulos_iguais(titulo, obra["title"]) and nomes_iguais(autor, nomes[0])):
            continue
        ids = [id_autor for id_autor, nome in zip(obra.get("author_key", []), nomes) if nomes_iguais(nome, nomes[0])]
        encontrados.append(dict(isbn=isbn or codigos[0], titulo=obra["title"], autor=limpar_nome(nomes[0]),
                                ids_openlibrary=ids, fonte_livro="Open Library"))
    if not encontrados:
        return {}
    # Uma pessoa pode ter registros duplicados: junta os IDs do mesmo autor, sem incluir os coautores
    primeiro = encontrados[0]
    for outro in encontrados[1:]:
        if nomes_iguais(primeiro["autor"], outro["autor"]):
            primeiro["ids_openlibrary"].extend(outro["ids_openlibrary"])
    return primeiro


def buscar_brasilapi(isbn):
    """Busca por ISBN na BrasilAPI, só para livros brasileiros (grupos 85 e 65)."""
    if not isbn.startswith(("97885", "97865")):
        return {}
    dados = consultar(f"https://brasilapi.com.br/api/isbn/v1/{isbn}")
    if validar_isbn(str(dados.get("isbn", ""))) == isbn and dados.get("authors"):
        return dict(isbn=isbn, titulo=dados.get("title", ""), autor=limpar_nome(dados["authors"][0]),
                    ids_openlibrary=[], fonte_livro="BrasilAPI/" + dados.get("provider", ""))
    return {}


def encontrar_livro(linha, autor):
    """Tenta os ISBNs do catálogo e depois título e autor. Devolve (livro, origem do ISBN)."""
    for isbn in dict.fromkeys(validar_isbn(i) for i in linha["isbn"].split("|")):
        if isbn:
            livro = buscar_openlibrary(isbn) or buscar_brasilapi(isbn)
            if livro:
                return livro, "catalogo"
    livro = buscar_openlibrary(titulo=linha["titulo"], autor=autor)
    return livro, "busca_titulo_edicao_nao_confirmada" if livro else ""


# 2. Identificar o autor

def qid_nos_registros(ids, nome):
    """Procura o identificador do Wikidata nos registros do autor na Open Library."""
    for id_autor in dict.fromkeys(ids):
        dados = consultar(f"https://openlibrary.org/authors/{id_autor}.json")
        qid = (dados.get("remote_ids") or {}).get("wikidata")
        if qid and nomes_iguais(nome, dados.get("name", "")):
            return qid
    return ""


def identificar_autor(livro):
    """O identificador do autor no Wikidata; '' se não houver."""
    qid = qid_nos_registros(livro["ids_openlibrary"], livro["autor"])
    if qid:
        return qid
    # Registro incompleto (ou vindo da BrasilAPI, sem IDs): tenta o mesmo livro por título e autor
    outro = buscar_openlibrary(titulo=livro["titulo"], autor=livro["autor"])
    novos = [id_autor for id_autor in outro.get("ids_openlibrary", []) if id_autor not in livro["ids_openlibrary"]]
    return qid_nos_registros(novos, livro["autor"])


# 3. Procurar o país

def entidade_wikidata(qid):
    """Os dados de um item do Wikidata (pessoa, lugar ou país)."""
    dados = consultar(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")
    entidades = list(dados.get("entities", {}).values())
    return entidades[0] if entidades else {}


def valores_wikidata(dados, propriedade):
    """Os valores de uma propriedade, ex.: P27 = cidadania, ignorando os marcados como obsoletos."""
    return [d["mainsnak"]["datavalue"]["value"] for d in dados.get("claims", {}).get(propriedade, [])
            if d.get("rank") != "deprecated" and d.get("mainsnak", {}).get("snaktype") == "value"]


def pais_wikidata(qid):
    """(nome, código ISO) de um país; Estados que já não existem ficam sem código."""
    dados = entidade_wikidata(qid)
    rotulos = dados.get("labels", {})
    nome = rotulos.get("pt", rotulos.get("en", {})).get("value", "")
    if not nome:
        return None
    iso = next(iter(valores_wikidata(dados, "P298")), "")  # P298 = código ISO
    if valores_wikidata(dados, "P576") or not pycountry.countries.get(alpha_3=iso):  # P576 = data de dissolução
        iso = ""
    return nome, iso


def encontrar_pais(autor, qid, autor_catalogo):
    """Devolve (países, critério): a cidadania e, se não houver, o país de nascimento."""
    pessoa = entidade_wikidata(qid)
    if not pessoa:
        return [], ""
    # Confere se o item é mesmo o autor: nome, tipo "ser humano" (P31 = Q5) e ano de nascimento (P569)
    nomes = [v["value"] for v in pessoa.get("labels", {}).values()]
    nomes += [v["value"] for lista in pessoa.get("aliases", {}).values() for v in lista]
    humano = any(v.get("id") == "Q5" for v in valores_wikidata(pessoa, "P31"))
    if not humano or not any(nomes_iguais(autor, nome) for nome in nomes):
        return [], "autor_nao_confirmado"
    ano = re.search(r"\b(\d{4})\s*[-–]", autor_catalogo) if nomes_iguais(autor, autor_catalogo) else None
    datas = valores_wikidata(pessoa, "P569")
    if ano and datas and not any(d["time"].startswith("+" + ano.group(1)) for d in datas):
        return [], "nascimento_divergente"

    cidadanias = valores_wikidata(pessoa, "P27")
    if cidadanias:
        return [pais_wikidata(c["id"]) for c in cidadanias], "cidadania"
    # Sem cidadania: usa o país (P17) do lugar de nascimento (P19), que é uma aproximação
    paises = []
    for local in valores_wikidata(pessoa, "P19"):
        lugar = entidade_wikidata(local["id"])
        paises += [pais_wikidata(p["id"]) for p in valores_wikidata(lugar, "P17")]
    return paises, "pais_nascimento" if any(paises) else ""


# Juntar tudo

def analisar_livro(linha):
    """Uma linha de saída para cada livro. O que não for resolvido fica vazio, e situacao diz o motivo."""
    autor_catalogo = linha["autores"].split("|")[0].split(";")[0].strip()
    resultado = dict(id=linha["id"], titulo=linha["titulo"], isbn="", origem_isbn="", autor_catalogo=autor_catalogo,
                     primeiro_autor="", autor_id="", pais="", pais_iso3="", criterio_pais="", fonte_pais="",
                     fonte_livro="", situacao="livro_ou_isbn_nao_encontrado")
    livro, origem = encontrar_livro(linha, autor_catalogo)
    if not livro:
        return resultado
    resultado.update(isbn=livro["isbn"], origem_isbn=origem, primeiro_autor=livro["autor"],
                     fonte_livro=livro["fonte_livro"])
    qid = identificar_autor(livro)
    resultado["autor_id"] = qid
    if not qid:
        resultado["situacao"] = "autor_sem_identificador"
        return resultado

    paises, criterio = encontrar_pais(livro["autor"], qid, autor_catalogo)
    paises = list(dict.fromkeys(p for p in paises if p))  # tira repetições e os itens sem nome
    resultado.update(pais=" | ".join(p[0] for p in paises), pais_iso3=" | ".join(p[1] for p in paises),
                     criterio_pais=criterio, fonte_pais="Wikidata" if paises else "")
    if paises:
        resultado["situacao"] = "encontrado"
    elif criterio in {"autor_nao_confirmado", "nascimento_divergente"}:
        resultado["situacao"] = criterio
    else:
        resultado["situacao"] = "pais_nao_encontrado"
    return resultado


def main():
    # python nacionalidade_autores.py 20 testa só os 20 primeiros livros e não salva nada
    teste = len(sys.argv) > 1
    livros = pd.read_csv(ENTRADA, dtype=str, keep_default_na=False)
    if teste:
        livros = livros.head(int(sys.argv[1]))

    inicio = time.time()
    resultados = []
    for i, linha in enumerate(livros.to_dict("records"), 1):
        resultados.append(analisar_livro(linha))
        print(f"{i}/{len(livros)} concluídos: {linha['titulo'][:65]}", flush=True)
        if not teste and i % SALVAR_A_CADA == 0:
            pd.DataFrame(resultados).to_csv(SAIDA, index=False)

    resultado = pd.DataFrame(resultados)
    print(f"Tempo total: {time.time() - inicio:.1f} segundos ({(time.time() - inicio) / len(livros):.1f} s por livro).")
    print(resultado["situacao"].value_counts().to_string())
    print(f"Livros com país: {(resultado['pais'] != '').sum()} de {len(resultado)}")
    if teste:
        print(resultado[["titulo", "primeiro_autor", "pais", "criterio_pais", "situacao"]].to_string())
    else:
        resultado.to_csv(SAIDA, index=False)


if __name__ == "__main__":
    main()
