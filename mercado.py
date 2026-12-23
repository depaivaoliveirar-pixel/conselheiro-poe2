"""Mercado: acha anúncios no site de troca da GGG para um lugar do equipamento e ordena pelo ganho no personagem.

Só LÊ o site (busca e consulta de anúncios, sem login), respeitando o limite de pedidos dele.
Não compra nada: quem negocia é o jogador, dentro do jogo.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import boneco
import imagens
import preco
from pob_motor import motor

API = "https://www.pathofexile.com/api/trade2/"
SITE = "https://www.pathofexile.com/trade2/search/poe2/"
CABECALHOS = {"User-Agent": "conselheiro-poe2/1.0", "Accept": "application/json", "Content-Type": "application/json"}
INTERVALO = 1.5  # segundos entre pedidos ao site
ultimo = 0.0
cache = {}  # (liga, lugar, máximo) -> (hora, resultado); evita repetir a mesma busca
trava = threading.Lock()  # uma busca por vez: o limite de pedidos do site é por IP

CATEGORIAS = {"Weapon 1": "weapon.sceptre", "Weapon 2": "armour.focus", "Helmet": "armour.helmet",
              "Body Armour": "armour.chest", "Gloves": "armour.gloves", "Boots": "armour.boots",
              "Amulet": "accessory.amulet", "Belt": "accessory.belt", "Ring 1": "accessory.ring", "Ring 2": "accessory.ring"}
RESISTENCIAS = {"Fogo": "explicit.stat_3372524247", "Gelo": "explicit.stat_4220027924", "Raio": "explicit.stat_1671376347"}
VIDA, ESCUDO, ESPIRITO = "explicit.stat_3299347043", "explicit.stat_3489782002", "explicit.stat_3981240776"
NIVEL_LACAIOS = "explicit.stat_2162097452"
MOEDAS = {"exalted": "Exalted Orb", "divine": "Divine Orb", "chaos": "Chaos Orb", "regal": "Regal Orb",
          "alch": "Orb of Alchemy", "transmute": "Orb of Transmutation", "aug": "Orb of Augmentation",
          "vaal": "Vaal Orb", "annul": "Orb of Annulment", "mirror": "Mirror of Kalandra"}
QUALIDADE = {0: "NORMAL", 1: "MAGIC", 2: "RARE", 3: "UNIQUE"}


ARQUIVO_BLOQUEIO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "bloqueio.json")


def _ler_bloqueio():
    try:
        with open(ARQUIVO_BLOQUEIO, encoding="utf-8") as f:
            return float(json.load(f).get("ate", 0))
    except (OSError, ValueError):
        return 0


bloqueado_ate = _ler_bloqueio()  # o site de troca mandou esperar: nada é pedido antes disso (vale mesmo se o app reiniciar)


def pedir(url, corpo=None):
    global ultimo, bloqueado_ate
    if time.time() < bloqueado_ate:
        raise RuntimeError(f"O site de troca pediu para esperar. Tente de novo em {int(bloqueado_ate - time.time())} s.")
    espera = INTERVALO - (time.time() - ultimo)
    if espera > 0:
        time.sleep(espera)
    ultimo = time.time()
    pedido = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo else None, headers=CABECALHOS)
    try:
        with urllib.request.urlopen(pedido, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as erro:
        if erro.code == 429:
            espera = int(erro.headers.get("Retry-After", "60") or 60)
            bloqueado_ate = time.time() + espera
            try:
                os.makedirs(os.path.dirname(ARQUIVO_BLOQUEIO), exist_ok=True)
                with open(ARQUIVO_BLOQUEIO, "w", encoding="utf-8") as f:
                    json.dump({"ate": bloqueado_ate}, f)
            except OSError:
                pass
            raise RuntimeError(f"O site pediu para esperar {espera} s. Tente depois.")
        raise RuntimeError(f"O site de troca respondeu {erro.code}.")
    except OSError:
        raise RuntimeError("Não consegui falar com o site de troca.")


def compra_direta():
    """Só anúncios com compra instantânea (não dependem do vendedor responder). Ligado por padrão; Ajustes desliga."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"), encoding="utf-8") as f:
            return bool(json.load(f).get("compra_direta", True))
    except (OSError, ValueError):
        return True


def consulta(b, lugar, maximo=None):
    """Busca pelo que o personagem precisa: ao menos 2 destes atributos no mesmo item."""
    filtros = []
    for r in b["resistencias"]:
        if r["agora"] < 75:
            filtros.append({"id": RESISTENCIAS[r["nome"]], "value": {"min": 15}})
    filtros += [{"id": VIDA, "value": {"min": 40}}, {"id": ESCUDO, "value": {"min": 30}}, {"id": ESPIRITO, "value": {"min": 10}}]
    if any("Minion Skills" in m for i in b["equipado"] for m in i["mods"]):
        filtros.append({"id": NIVEL_LACAIOS, "value": {"min": 1}})
    filtros_gerais = {"type_filters": {"filters": {"category": {"option": CATEGORIAS[lugar]}}}}
    if maximo:
        filtros_gerais["trade_filters"] = {"filters": {"price": {"option": "exalted", "max": maximo}}}
    return {"query": {"status": {"option": "securable" if compra_direta() else "online"}, "filters": filtros_gerais,
                      "stats": [{"type": "count", "value": {"min": 2}, "filters": filtros}]},
            "sort": {"price": "asc"}}


def limpar(texto):
    texto = re.sub(r"\[[^\]|]*\|([^\]]*)\]", r"\1", texto)
    return re.sub(r"\[([^\]]*)\]", r"\1", texto)


def texto_do_item(x):
    """Anúncio do site -> texto no formato que o jogo copia (o PoB entende)."""
    linhas = ["Rarity: " + QUALIDADE.get(x.get("frameType"), "NORMAL")]
    if x.get("name"):
        linhas.append(x["name"])
    linhas += [x.get("typeLine", ""), "--------", f"Item Level: {x.get('ilvl', 1)}", "--------"]
    for chave, marca in (("enchantMods", " (enchant)"), ("runeMods", " (rune)"), ("implicitMods", " (implicit)")):
        linhas += [limpar(m["description"] if isinstance(m, dict) else m) + marca for m in x.get(chave, [])]
    linhas.append("--------")
    for chave in ("fracturedMods", "explicitMods", "desecratedMods"):
        linhas += [limpar(m["description"] if isinstance(m, dict) else m) for m in x.get(chave, [])]
    return "\n".join(linhas)


def ajustar(numeros, b):
    """Resistências na estimativa do ato atual, com teto de 75 (igual à tela do personagem)."""
    numeros = dict(numeros)
    for chave in ("fogo", "gelo", "raio"):
        numeros[chave] = min(75, numeros[chave] + b["ajuste"])
    return numeros


def pontos(b, antes, depois):
    """Nota grosseira do ganho: dano e vida em %, resistência que faltava fechada, espírito."""
    def pct(chave, peso):
        return peso * 100 * (depois[chave] - antes[chave]) / antes[chave] if antes[chave] else 0
    nota = pct("dano", 1) + pct("vida", 1) + pct("escudo", 0.5) + 0.3 * (depois["espirito"] - antes["espirito"])
    for chave, nome in (("fogo", "Fogo"), ("gelo", "Gelo"), ("raio", "Raio")):
        nota += 0.5 * (depois[chave] - antes[chave]) if antes[chave] < 75 or depois[chave] < antes[chave] else 0
    return nota


def link_do_anuncio(conta, base):
    """Endereço de uma busca no site de troca só com os itens daquele vendedor e daquela base (cai direto no anúncio)."""
    if not conta or not base:
        raise ValueError("Faltam o vendedor e o tipo do item.")
    liga = preco.liga()
    corpo = {"query": {"status": {"option": "any"}, "type": base,
                       "filters": {"trade_filters": {"filters": {"account": {"input": conta}}}}},
             "sort": {"price": "asc"}}
    with trava:
        busca = pedir(API + "search/poe2/" + urllib.parse.quote(liga), corpo)
    return {"link": SITE + urllib.parse.quote(liga) + "/" + busca["id"], "total": busca["total"]}


def procurar(lugar, teto=None, quantidade=20):
    """teto: preço máximo em exalted (opcional)."""
    if lugar not in CATEGORIAS:
        raise LookupError("Lugar do equipamento desconhecido.")
    with trava:
        return _procurar(lugar, teto, quantidade)


def _procurar(lugar, maximo, quantidade):
    b = boneco.coletar()
    liga = preco.liga()
    guardado = cache.get((liga, lugar, maximo))
    if guardado and time.time() - guardado[0] < 300:
        return guardado[1]
    busca = pedir(API + "search/poe2/" + urllib.parse.quote(liga), consulta(b, lugar, maximo))
    anuncios = []
    ids = busca["result"][:quantidade]
    for i in range(0, len(ids), 10):
        anuncios += pedir(API + "fetch/" + ",".join(ids[i:i + 10]) + "?query=" + busca["id"])["result"]
    if not anuncios:
        return {"liga": liga, "total": busca["total"], "lugar": lugar, "achados": [], "link": SITE + urllib.parse.quote(liga) + "/" + busca["id"]}
    caminho = os.path.join(boneco.POB, b["arquivo"])
    resultados = motor.comparar_varios(caminho, [texto_do_item(a["item"]) for a in anuncios])
    taxas = preco.consultar(sorted(set(MOEDAS[a["listing"]["price"]["currency"]] for a in anuncios
                                       if a["listing"].get("price") and a["listing"]["price"]["currency"] in MOEDAS)) or ["Exalted Orb"])
    exaltados = {}
    for nome, lista in taxas["achados"].items():
        exato = next((x for x in lista if x["nome"].lower() == nome.lower()), None)
        if exato:
            exaltados[nome] = exato["exaltados"]
    achados = []
    for posicao, (a, r) in enumerate(zip(anuncios, resultados), 1):
        if r.get("erro") or not r.get("trocas"):
            continue
        troca = next((t for t in r["trocas"] if t["lugar"] == lugar), r["trocas"][0])
        r["antes"], troca["depois"] = ajustar(r["antes"], b), ajustar(troca["depois"], b)
        p = a["listing"].get("price") or {}
        em_ex = p.get("amount", 0) * exaltados[MOEDAS[p["currency"]]] if p.get("currency") in MOEDAS and MOEDAS[p["currency"]] in exaltados else None
        item = a["item"]
        achados.append({"nome": (item.get("name") + " " if item.get("name") else "") + item.get("typeLine", ""),
                        "nivel": r["nivel"], "preco": f"{p.get('amount', '?')} {p.get('currency', '')}".strip(), "exaltados": em_ex,
                        "sai": troca["sai"], "antes": r["antes"], "depois": troca["depois"],
                        "nota": pontos(b, r["antes"], troca["depois"]), "ignoradas": r["ignoradas"],
                        "mods": [limpar(m["description"]) for k in ("implicitMods", "explicitMods") for m in item.get(k, [])],
                        "mensagem": a["listing"].get("whisper", ""), "direta": compra_direta(), "taxa": a["listing"].get("fee"), "online": bool(a["listing"]["account"].get("online")),
                        "texto": texto_do_item(item), "lugar_troca": troca["lugar"], "conta": a["listing"]["account"].get("name", ""), "base": item.get("baseType") or item.get("typeLine", ""),
                        "posicao": posicao, "valor": p.get("amount"), "moeda": MOEDAS.get(p.get("currency"), p.get("currency", ""))})
    try:  # ícone da moeda do preço, para mostrar o que levar no inventário
        icones = imagens.enderecos(["File:%s inventory icon.png" % m for m in {x["moeda"] for x in achados if x["moeda"]}])
    except Exception:
        icones = {}
    for x in achados:
        x["moeda_imagem"] = icones.get("File:%s inventory icon.png" % x["moeda"], "")
    achados.sort(key=lambda x: -x["nota"])
    resposta = {"liga": liga, "total": busca["total"], "lugar": lugar, "achados": achados[:8],
                "link": SITE + urllib.parse.quote(liga) + "/" + busca["id"], "horas": b["horas"], "ato": b["ato"] if b["ajuste"] else None,
                "ajuste": b["ajuste"]}
    cache[(liga, lugar, maximo)] = (time.time(), resposta)
    return resposta
