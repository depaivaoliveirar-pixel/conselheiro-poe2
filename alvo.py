"""Números alvo (vida, escudo de energia, mana) do estágio de endgame do guia.

Converte o guia (.build do Mobalytics) em uma build do Path of Building e pede os números ao motor
do PoB (sem abrir o programa). É uma estimativa: o guia não traz nível, runas nem configurações.
Só leitura: o arquivo do personagem não é alterado (a conta é feita em uma cópia temporária).
"""
import copy
import json
import os
import re
import tempfile
import xml.etree.ElementTree as ET

import atualizar_build
import boneco
import passivas
from pob_motor import motor

AQUI = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(AQUI, "cache", "alvo.json")
NIVEL_ALVO = 95  # nível usado na estimativa do endgame
LUGARES = {"Weapon1": "Weapon 1", "Offhand1": "Weapon 2", "Helm1": "Helmet", "BodyArmour1": "Body Armour",
           "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet", "Belt1": "Belt", "Ring1": "Ring 1", "Ring2": "Ring 2"}


def _texto_item(slot, usados):
    """Item no formato de texto que o PoB entende. Único: usa o item do personagem com o mesmo nome."""
    extra = slot.get("additional_text")
    if not extra:
        return usados.get(slot.get("unique_name") or "")
    linhas = extra.split("\n")
    mods = [re.sub(r"^\d+\.\s*", "", l) for l in linhas[1:]]
    return "\n".join(["Rarity: RARE", "Alvo do guia", linhas[0], "Item Level: 84"] + mods)


def _estagio_do_guia(titulo, nome_build):
    fonte = None
    try:
        with open(os.path.join(AQUI, "builds", f"{nome_build}.md"), encoding="utf-8") as f:
            fonte = re.search(r"^Fonte: (.+)$", f.read(), re.M)
    except OSError:
        pass
    for chave, estagios in atualizar_build.carregar(atualizar_build.PLANNER).items():
        if fonte and estagios[0].get("link", chave) != fonte[1]:
            continue
        for e in estagios:
            if e["name"].split(" - [")[0] == titulo:
                return e
    return None


def construir_xml(modelo, estagio):
    """XML do PoB: a cópia do personagem com as peças e as passivas do estágio do guia."""
    arvore = ET.parse(modelo)
    raiz = arvore.getroot()
    raiz.find("Build").set("level", str(NIVEL_ALVO))
    _, ligacao = passivas.arvore()
    nos = [str(ligacao[p["id"]]) for p in estagio.get("passives", []) if p["id"] in ligacao]
    spec = raiz.find("Tree").findall("Spec")[int(raiz.find("Tree").get("activeSpec", "1")) - 1]
    spec.set("nodes", ",".join(nos))
    itens = raiz.find("Items")
    usados = {}
    for it in itens.findall("Item"):
        t = (it.text or "").strip().split("\n")
        if len(t) > 1:
            usados[t[1].strip()] = it.text.strip()
    conjunto = itens.find("ItemSet")
    for it in itens.findall("Item"):
        itens.remove(it)
    ids = {}
    for n, slot in enumerate(estagio.get("inventory_slots", []), start=100):
        lugar = LUGARES.get(slot["inventory_id"])
        texto = _texto_item(slot, usados) if lugar else None
        if texto:
            e = ET.SubElement(itens, "Item", id=str(n))
            e.text = "\n" + texto + "\n"
            ids[lugar] = n
    for s in conjunto.findall("Slot"):
        s.set("itemId", str(ids.get(s.get("name"), 0)))
    return arvore, len(nos)


def calcular(titulo=None):
    """{vida, escudo, mana, nivel, estagio, aproximado} ou {"erro": ...}."""
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    atual = dados["atual"]
    modelo = os.path.join(boneco.POB, dados["pob"][atual])
    titulo = titulo or dados.get("estagio", {}).get(atual)
    estagio = _estagio_do_guia(titulo, dados["personagens"].get(atual))
    if not estagio:
        return {"erro": "Não achei esse estágio no guia."}
    chave = f"{atual}|{titulo}|{estagio.get('_data')}|{os.path.getmtime(modelo)}"
    try:
        with open(CACHE, encoding="utf-8") as f:
            guardado = json.load(f)
    except (OSError, ValueError):
        guardado = {}
    if guardado.get("chave") == chave:
        return guardado["valor"]
    arvore, n_nos = construir_xml(modelo, estagio)
    with tempfile.TemporaryDirectory() as pasta:
        temp = os.path.join(pasta, "alvo.xml")
        arvore.write(temp, encoding="utf-8", xml_declaration=True)
        antes = motor.comparar(temp, "@@BASE@@")["antes"]
    valor = {"vida": round(antes["vida"]), "escudo": round(antes["escudo"]), "mana": round(antes["mana"]),
             "nivel": NIVEL_ALVO, "estagio": titulo, "passivas": n_nos, "aproximado": True}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump({"chave": chave, "valor": valor}, f)
    return valor


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(calcular(*sys.argv[1:2]))
