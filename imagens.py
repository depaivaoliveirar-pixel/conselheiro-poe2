"""Endereços das imagens na wiki do jogo (poe2wiki.net).

Só guarda o endereço (cache/imagens.json): a janela carrega a imagem direto da wiki.
A arte é da GGG e não vai no pacote do app.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

ARQUIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "imagens.json")
API = "https://www.poe2wiki.net/api.php?"
SEMANA = 7 * 24 * 3600


def candidatos(item):
    """Nomes que podem ter imagem, do melhor para o pior."""
    nome, base = item["nome"], item["base"]
    lista = [nome] if item["raridade"] in ("UNIQUE", "RELIC") else []
    # item mágico vem como "Prefixo Base of the X" e base com runa como "Runeforged Base"
    palavras = base.split(" of ")[0].split()
    trechos = [palavras[i:j] for i in range(len(palavras)) for j in range(i + 1, len(palavras) + 1)]
    trechos.sort(key=len, reverse=True)
    return lista + [base] + [" ".join(t) for t in trechos if len(t) > 1 and " ".join(t) != base]


def consultar(titulos):
    """{título pedido: endereço ou ""}."""
    achados = {}
    for i in range(0, len(titulos), 50):
        lote = titulos[i:i + 50]
        pedido = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url",
                  "redirects": 1, "titles": "|".join(lote)}
        req = urllib.request.Request(API + urllib.parse.urlencode(pedido),
                                     headers={"User-Agent": "conselheiro-poe2/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.load(r)["query"]
        trocas = {t["from"]: t["to"] for t in d.get("normalized", []) + d.get("redirects", [])}
        paginas = {p["title"]: p.get("imageinfo") for p in d["pages"].values()}
        for titulo in lote:
            final = titulo
            for _ in range(2):  # acerto de maiúsculas e depois redirecionamento
                final = trocas.get(final, final)
            info = paginas.get(final)
            achados[titulo] = info[0]["url"] if info else ""
    return achados


def enderecos(titulos):
    """Como consultar(), com cache. Sem internet, devolve o que tiver guardado."""
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    agora = time.time()
    # o que não foi achado é procurado de novo depois de uma semana
    novos = [t for t in dict.fromkeys(titulos)
             if t not in cache or (not cache[t][0] and agora - cache[t][1] > SEMANA)]
    if novos:
        try:
            cache.update({t: [u, agora] for t, u in consultar(novos).items()})
            os.makedirs(os.path.dirname(ARQUIVO), exist_ok=True)
            with open(ARQUIVO, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except (OSError, ValueError, KeyError) as erro:
            print("Imagens da wiki indisponíveis:", repr(erro))
    return {t: cache.get(t, [""])[0] for t in titulos}


def ilustrar(boneco):
    """Acrescenta i["imagem"] em cada item equipado e boneco["arte"] (retrato da classe)."""
    titulo = "File:{} inventory icon.png".format
    urls = enderecos([titulo(c) for i in boneco["equipado"] for c in candidatos(i)])
    for i in boneco["equipado"]:
        i["imagem"] = next((urls[titulo(c)] for c in candidatos(i) if urls[titulo(c)]), "")
    nomes = [n for n in (boneco.get("classe"), boneco.get("classe_base")) if n and n != "None"]
    artes = [f"File:{n} portrait.png" for n in nomes]
    urls = enderecos(artes)
    boneco["arte"] = next((urls[a] for a in artes if urls[a]), "")
    cenas = [f"File:{n} official art.jpg" for n in nomes] + [f"File:{n} character class.jpg" for n in nomes]
    urls = enderecos(cenas)
    cena = next((urls[a] for a in cenas if urls[a]), "")
    # a imagem original é enorme: pede à wiki uma cópia de 1600 pixels de largura
    m = cena and re.match(r"(.*/images)/(\w/\w\w)/([^/]+)$", cena)
    boneco["cena"] = f"{m.group(1)}/thumb/{m.group(2)}/{m.group(3)}/1600px-{m.group(3)}" if m else ""
