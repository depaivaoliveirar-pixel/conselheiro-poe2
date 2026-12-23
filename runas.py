"""Soluções baratas com runas: encaixes vazios (ou que dá para abrir) que fecham a resistência que falta.

Os dados das runas vêm do próprio Path of Building (Data\\ModRunes.lua). Preço: poe.ninja.
Regra de encaixes (comunidade, confira no jogo): Artificer's Orb abre 1 encaixe a mais; máximo 2 no peitoral
e em arma de duas mãos, 1 nos demais.
"""
import os
import re

import boneco
import preco

ELEMENTOS = {"Fire": "Fogo", "Cold": "Gelo", "Lightning": "Raio"}
LUGARES = {"Helmet": "armour", "Body Armour": "armour", "Gloves": "armour", "Boots": "armour"}
NOMES = {"Helmet": "elmo", "Body Armour": "peitoral", "Gloves": "luvas", "Boots": "botas"}
_cache = {}


def _arquivo():
    return os.path.join(os.path.dirname(boneco.POB.rstrip("\\/")), "..", "Path of Building Community (PoE2)", "Data", "ModRunes.lua") \
        if False else os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)", "Data", "ModRunes.lua")


def tabela():
    """[{nome, elemento, valor, nivel}] das runas de resistência para armadura."""
    if "t" in _cache:
        return _cache["t"]
    saida = []
    try:
        with open(_arquivo(), encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return []
    for m in re.finditer(r'\n\t\["([^"]+ Rune)"\] = \{(.*?)\n\t\},', texto, re.S):
        nome, corpo = m.groups()
        bloco = re.search(r'\["armour"\] = \{(.*?)\n\t\t\},', corpo, re.S)
        if not bloco:
            continue
        mod = re.search(r'"\+(\d+)% to (Fire|Cold|Lightning) Resistance"', bloco[1])
        nivel = re.search(r"levelReq = (\d+)", bloco[1])
        if mod:
            saida.append({"nome": nome, "elemento": ELEMENTOS[mod[2]], "valor": int(mod[1]), "nivel": int(nivel[1]) if nivel else 0})
    _cache["t"] = saida
    return saida


def _precos(nomes):
    r = preco.consultar(sorted(set(nomes)))
    saida = {}
    for n, lista in r["achados"].items():
        exato = next((x for x in lista if x["nome"].lower() == n.lower()), None)
        if exato:
            saida[n] = exato["exaltados"]
    return saida


def sugerir(b=None):
    b = b or boneco.coletar()
    runas = [r for r in tabela() if r["nivel"] <= b["nivel"]]
    faltam = {r["nome"]: round(75 - r["agora"]) for r in b["resistencias"] if r["agora"] < 75}
    encaixes = []
    for i in b["equipado"]:
        if i["lugar"] not in LUGARES:
            continue
        capacidade = 2 if i["lugar"] == "Body Armour" else 1
        encaixes.append({"lugar": i["lugar"], "item": i["nome"], "vazios": max(0, i.get("encaixes", 0) - len(i.get("runas", []))),
                         "abrir": 0 if i.get("corrompido") else max(0, capacidade - i.get("encaixes", 0))})
    vazios = [e for e in encaixes for _ in range(e["vazios"])]
    abrir = [e for e in encaixes for _ in range(e["abrir"])]
    r = {"faltam": faltam, "encaixes_vazios": len(vazios), "encaixes_abrir": len(abrir), "sugestoes": [], "total": None, "aviso": ""}
    if not faltam:
        r["aviso"] = "As resistências já fecham 75%. Nada para resolver com runas."
        return r
    if not runas:
        r["aviso"] = "Não achei os dados das runas no Path of Building."
        return r
    preco_runa = _precos([x["nome"] for x in runas])
    restante, total, usados = dict(faltam), 0.0, []
    for origem, lista in (("vazio", vazios), ("abrir", abrir)):
        for e in lista:
            if not restante:
                break
            elem = max(restante, key=restante.get)
            candidatas = [x for x in runas if x["elemento"] == elem and x["nome"] in preco_runa]
            if not candidatas:
                break
            cobre = sorted([x for x in candidatas if x["valor"] >= restante[elem]], key=lambda x: preco_runa[x["nome"]])
            escolhida = cobre[0] if cobre else max(candidatas, key=lambda x: (x["valor"], -preco_runa[x["nome"]]))
            restante[elem] = restante[elem] - escolhida["valor"]
            if restante[elem] <= 0:
                del restante[elem]
            total += preco_runa[escolhida["nome"]]
            usados.append({"lugar": NOMES[e["lugar"]], "item": e["item"], "runa": escolhida["nome"], "efeito": f"+{escolhida['valor']}% resistência a {elem.lower()}",
                           "preco": round(preco_runa[escolhida["nome"]], 1), "precisa_abrir": origem == "abrir"})
    r["sugestoes"], r["ainda_faltam"] = usados, restante
    r["total"] = round(total, 1)
    if any(u["precisa_abrir"] for u in usados):
        ex = _precos(["Artificer's Orb"]).get("Artificer's Orb")
        r["orb"] = round(ex, 1) if ex else None
        r["orbs"] = sum(1 for u in usados if u["precisa_abrir"])
        if ex:
            r["total"] = round(total + ex * r["orbs"], 1)
    if not usados:
        r["aviso"] = "Sem encaixe vazio nem como abrir (peças corrompidas ou já cheias)."
    return r
