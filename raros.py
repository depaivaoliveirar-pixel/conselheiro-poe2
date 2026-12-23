"""Estima o preço de um item RARO pelos anúncios parecidos no site de troca (nada de IA, nada de chute).

Como funciona: lê os mods do item (texto em inglês copiado com Ctrl+C), procura no site anúncios do mesmo
tipo que tenham a maioria desses mods com valores parecidos (a partir de 85% do valor) e olha os mais baratos.
O preço mostrado é o dos anúncios parecidos, não uma garantia de venda. Poucos anúncios = pouca confiança.
"""
import json
import os
import re
import statistics
import time
import urllib.parse

import mercado
import preco

AQUI = os.path.dirname(os.path.abspath(__file__))
STATS = os.path.join(AQUI, "cache", "trade2_stats.json")
cache = {}  # texto -> (hora, resultado)

CLASSES = {"Body Armours": "armour.chest", "Helmets": "armour.helmet", "Gloves": "armour.gloves", "Boots": "armour.boots",
           "Amulets": "accessory.amulet", "Rings": "accessory.ring", "Belts": "accessory.belt", "Foci": "armour.focus",
           "Sceptres": "weapon.sceptre", "Shields": "armour.shield", "Bucklers": "armour.buckler", "Quivers": "armour.quiver",
           "Staves": "weapon.staff", "Wands": "weapon.wand", "Bows": "weapon.bow", "Crossbows": "weapon.crossbow",
           "Two Hand Maces": "weapon.twomace", "One Hand Maces": "weapon.onemace", "Spears": "weapon.spear",
           "Quarterstaves": "weapon.warstaff", "Flails": "weapon.flail", "Talismans": "weapon.talisman"}
IGNORAR = ("Attribute Requirements",)  # mods que quase não mudam o preço
NUM = r"[+-]?\d+(?:\.\d+)?(?:\(\d+(?:\.\d+)?-\d+(?:\.\d+)?\))?"


def tabela_de_mods():
    """texto do mod (com #) -> id do site. Baixa uma vez e guarda em cache/."""
    if os.path.exists(STATS) and time.time() - os.path.getmtime(STATS) < 7 * 86400:
        with open(STATS, encoding="utf-8") as f:
            return json.load(f)
    dados = mercado.pedir(mercado.API + "data/stats")
    tabela = {}
    for grupo in dados["result"]:
        if grupo["label"] == "Explicit":
            for e in grupo["entries"]:
                tabela.setdefault(e["text"], e["id"])
    os.makedirs(os.path.dirname(STATS), exist_ok=True)
    with open(STATS, "w", encoding="utf-8") as f:
        json.dump(tabela, f)
    return tabela


def ler_item(texto):
    """Devolve {classe, base, raro, mods: [(modelo, valor)]} ou None se não for item raro em inglês."""
    blocos = [b.strip().splitlines() for b in re.split(r"\n-{4,}\n?", texto.replace("\r", ""))]
    cabeca = blocos[0] if blocos else []
    classe = next((l.split(":", 1)[1].strip() for l in cabeca if l.startswith("Item Class:")), "")
    raridade = next((l.split(":", 1)[1].strip() for l in cabeca if l.startswith("Rarity:")), "")
    nomes = [l for l in cabeca if ":" not in l]
    if raridade != "Rare" or len(nomes) < 2:
        return None
    mods = []
    for bloco in blocos[1:]:
        if not bloco or not bloco[0].startswith("{") or "Modifier" not in bloco[0] or "Unique" in bloco[0]:
            continue
        for linha in bloco[1:]:
            if linha.startswith("{"):
                continue
            numeros = re.findall(NUM, linha)
            if not numeros:
                continue
            valores = [float(re.match(r"[+-]?\d+(?:\.\d+)?", n).group()) for n in numeros]
            modelo = re.sub(NUM, "#", linha).lstrip("+").strip()
            modelo = re.sub(r"\s*\((?:implicit|crafted|fractured|desecrated|enchant|augmented)\)\s*$", "", modelo)
            mods.append((modelo, sum(valores) / len(valores)))
    return {"classe": classe, "base": nomes[1], "nome": " ".join(nomes), "mods": mods}


def montar_consulta(item, tabela, minimo_acertos=None):
    filtros, usados = [], []
    for modelo, valor in item["mods"]:
        if any(j in modelo for j in IGNORAR) or "reduced" in modelo:
            continue
        id_ = tabela.get(modelo) or tabela.get(modelo + " (Local)")
        if not id_:
            continue
        minimo = int(valor * 0.85) if valor == int(valor) else round(valor * 0.85, 2)
        filtros.append({"id": id_, "value": {"min": minimo}})
        usados.append(modelo)
    if len(filtros) < 2:
        return None, usados
    acertos = minimo_acertos or max(2, round(len(filtros) * 0.6))
    gerais = {}
    if item["classe"] in CLASSES:
        gerais["type_filters"] = {"filters": {"category": {"option": CLASSES[item["classe"]]},
                                              "rarity": {"option": "nonunique"}}}
        consulta = {"query": {"status": {"option": "online"}, "filters": gerais,
                              "stats": [{"type": "count", "value": {"min": min(acertos, len(filtros))}, "filters": filtros}]},
                    "sort": {"price": "asc"}}
    else:  # classe desconhecida: usa o tipo da base
        consulta = {"query": {"status": {"option": "online"}, "type": item["base"],
                              "stats": [{"type": "count", "value": {"min": min(acertos, len(filtros))}, "filters": filtros}]},
                    "sort": {"price": "asc"}}
    return consulta, usados


def em_exaltados(anuncios):
    moedas = sorted({mercado.MOEDAS[a["listing"]["price"]["currency"]] for a in anuncios
                     if a["listing"].get("price") and a["listing"]["price"].get("currency") in mercado.MOEDAS}) or ["Exalted Orb"]
    taxas = preco.consultar(moedas)
    exaltados = {}
    for nome, lista in taxas["achados"].items():
        exato = next((x for x in lista if x["nome"].lower() == nome.lower()), None)
        if exato:
            exaltados[nome] = exato["exaltados"]
    saida = []
    for a in anuncios:
        p = a["listing"].get("price") or {}
        nome = mercado.MOEDAS.get(p.get("currency"))
        if nome in exaltados:
            saida.append((p["amount"] * exaltados[nome], f"{p['amount']:g} {p['currency']}"))
    return saida


def estimar(texto):
    item = ler_item(texto)
    if not item:
        return {"aviso": "Só estimo preço de item raro, copiado em inglês (Ctrl+C no jogo)."}
    chave = texto.strip()
    guardado = cache.get(chave)
    if guardado and time.time() - guardado[0] < 600:
        return guardado[1]
    with mercado.trava:
        tabela = tabela_de_mods()
        liga = preco.liga()
        consulta, usados = montar_consulta(item, tabela)
        if not consulta:
            return {"aviso": "Não consegui reconhecer mods suficientes desse item para procurar parecidos."}
        busca = mercado.pedir(mercado.API + "search/poe2/" + urllib.parse.quote(liga), consulta)
        if busca.get("total", 0) < 4:  # poucos parecidos: aceita um mod a menos
            c2, _ = montar_consulta(item, tabela, max(2, consulta["query"]["stats"][0]["value"]["min"] - 1))
            busca = mercado.pedir(mercado.API + "search/poe2/" + urllib.parse.quote(liga), c2)
        link = mercado.SITE + urllib.parse.quote(liga) + "/" + busca["id"]
        ids = busca["result"][:10]
        anuncios = mercado.pedir(mercado.API + "fetch/" + ",".join(ids) + "?query=" + busca["id"])["result"] if ids else []
        valores = em_exaltados(anuncios) if anuncios else []
    r = {"item": item["nome"], "total": busca.get("total", 0), "usados": len(usados), "link": link, "liga": liga}
    if not valores:
        r["aviso"] = "Não achei anúncios parecidos. Isso costuma indicar item sem muita procura."
    else:
        precos = sorted(v[0] for v in valores)
        r.update(baratos=[v[1] for v in sorted(valores)[:3]], minimo=round(precos[0], 1), mediana=round(statistics.median(precos), 1),
                 maximo=round(precos[-1], 1), amostra=len(precos))
        r["confianca"] = "boa" if busca["total"] >= 15 and len(precos) >= 8 else "média" if busca["total"] >= 6 else "baixa"
    cache[chave] = (time.time(), r)
    return r


cache_troca = {}  # (nome, base) -> (hora, resultado)


def preco_troca(nome, base=None):
    """Preço de um ÚNICO pelos anúncios online do site de troca: os mais baratos e a mediana dos 10 primeiros."""
    chave = (nome, base)
    guardado = cache_troca.get(chave)
    if guardado and time.time() - guardado[0] < 600:
        return guardado[1]
    with mercado.trava:
        liga = preco.liga()
        consulta = {"query": {"status": {"option": "online"}, "name": nome, "stats": [{"type": "and", "filters": []}]},
                    "sort": {"price": "asc"}}
        if base:
            consulta["query"]["type"] = base
        busca = mercado.pedir(mercado.API + "search/poe2/" + urllib.parse.quote(liga), consulta)
        link = mercado.SITE + urllib.parse.quote(liga) + "/" + busca["id"]
        ids = busca["result"][:10]
        anuncios = mercado.pedir(mercado.API + "fetch/" + ",".join(ids) + "?query=" + busca["id"])["result"] if ids else []
        valores = em_exaltados(anuncios) if anuncios else []
    r = {"nome": nome, "total": busca.get("total", 0), "link": link}
    if valores:
        precos = sorted(v[0] for v in valores)
        r.update(baratos=[v[1] for v in sorted(valores)[:5]], minimo=round(precos[0], 1),
                 mediana=round(statistics.median(precos), 1), amostra=len(precos))
    cache_troca[chave] = (time.time(), r)
    return r


if __name__ == "__main__":
    import sys
    print(json.dumps(estimar(open(sys.argv[1], encoding="utf-8").read()), ensure_ascii=False, indent=1))
