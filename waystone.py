"""Aviso de Waystone perigosa: quais linhas do mapa pesam, lidas do texto copiado (Ctrl+C ou F8).

A lista de linhas e os códigos de busca vêm do SinxVision Overlay, de KoraSinx, usados com autorização.
Os níveis de cada linha (evitar, cuidado, livre) são do jogador e ficam em waystones.json (pessoal).
"""
import glob
import json
import os
import re
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(AQUI, "waystones.json")
EVITE, CUIDADO, BOM, SEM_VER = "EVITE ESTE MAPA", "MAPA COM CUIDADO", "MAPA BOM", "IDENTIFIQUE ANTES"
LIMITE = 250   # letras que cabem na busca do baú
VALE = 30 * 60  # uma pedra copiada há mais tempo que isso não deve ser a que foi aberta

# (código, nome, nível de fábrica: 2 evitar, 1 cuidado, 0 livre; trecho para achar; exemplo da linha do jogo)
LINHAS = [
    ("recarga", "Menos recarga", 2, "cooldown rec", "Players have 40% less Cooldown Recovery Rate"),
    ("recuperacao", "Menos recuperação de vida e escudo", 2, "less recovery", "Players have 40% less Recovery Rate of Life and Energy Shield"),
    ("mana", "Chão que suga mana", 0, "siphon", "Area has patches of Mana Siphoning Ground"),
    ("temporal", "Temporal Chains", 0, "temporal", "Players are periodically Cursed with Temporal Chains"),
    ("penetra", "Penetra resistência", 0, "penetrat", "Monster Damage Penetrates 15% Elemental Resistances"),
    ("fraqueza", "Elemental Weakness", 0, "al weak", "Players are periodically Cursed with Elemental Weakness"),
    ("precisao", "Mais precisão", 2, "accuracy", "Monsters have 40% increased Accuracy Rating"),
    ("enfeeble", "Enfeeble", 0, "enfeeble", "Players are periodically Cursed with Enfeeble"),
    ("rapidos", "Monstros mais rápidos", 0, "cast and", "Monsters have 14% increased Attack, Cast and Movement Speed"),
    ("critico", "Mais chance de crítico", 0, "ed crit", "Monsters have 300% increased Critical Hit Chance"),
    ("dano_critico", "Crítico mais forte", 0, "% critical", "Monsters have +40% Critical Damage Bonus"),
    ("projeteis", "Projéteis a mais", 0, "projectile", "Monsters fire 2 additional Projectiles"),
    ("area", "Área maior", 0, "of effect", "Monsters have 50% increased Area of Effect"),
    ("caos", "Dano extra de caos", 0, "extra chaos", "Monsters deal 15% of Damage as Extra Chaos"),
    ("gelo", "Dano extra de gelo", 0, "extra cold", "Monsters deal 15% of Damage as Extra Cold"),
    ("fogo", "Dano extra de fogo", 0, "extra fire", "Monsters deal 15% of Damage as Extra Fire"),
    ("raio", "Dano extra de raio", 0, "extra light", "Monsters deal 15% of Damage as Extra Lightning"),
    ("chao_gelo", "Chão de gelo", 0, "chilled", "Area has patches of Chilled Ground"),
    ("chao_fogo", "Chão de fogo", 0, "ignited", "Area has patches of Ignited Ground"),
    ("chao_raio", "Chão de choque", 0, "shocked", "Area has patches of Shocked Ground"),
    ("veneno", "Veneno ao bater", 0, "poison", "Monsters have 40% chance to Poison on Hit"),
    ("sangra", "Sangramento ao bater", 0, "bleed", "Monsters have 40% chance to inflict Bleeding on Hit"),
    ("escudo", "Monstros com escudo", 0, "extra max", "Monsters gain 30% of maximum Life as Extra maximum Energy Shield"),
    ("armadura", "Monstros com armadura", 0, "are armo", "Monsters are Armoured"),
    ("esquiva", "Monstros com esquiva", 0, "evasive", "Monsters are Evasive"),
    ("frasco", "Menos carga de frasco", 0, "flask", "Players gain 30% reduced Flask Charges"),
    ("atordoa", "Atordoam mais", 0, "stun b", "Monsters have 40% increased Stun Buildup"),
    ("resistencia_max", "Menos resistência máxima", 0, "maximum player", "-7% maximum Player Resistances"),
    ("dano", "Mais dano dos monstros", 0, "increased monster damage", "19% increased Monster Damage"),
    ("vida", "Mais vida dos monstros", 0, "more monster life", "30% more Monster Life"),
    ("resistencia_deles", "Monstros com resistência", 0, "monster elemental resi", "+34% Monster Elemental Resistances"),
    ("efeitos", "Queimam, congelam e chocam mais", 0, "ailment application", "Monster have 113% increased Elemental Ailment Application"),
    ("quebra", "Quebram armadura", 0, "break armour", "Monsters Break Armour equal to 25% of Physical Damage dealt"),
    ("limiar", "Mais difíceis de atordoar", 0, "threshold", "Monsters have 40% increased Stun Threshold"),
    ("maldicao", "Maldição pega menos neles", 0, "less effect", "40% less effect of Curses on Monsters"),
    ("tira_critico", "Seu crítico dói menos", 0, "reduced extra", "Monsters take 30% reduced Extra Damage from Critical Hits"),
    ("raizes", "Grasping Vines", 0, "vines", "Monsters inflict 1 Grasping Vines on Hit"),
]
# os codigos curtos do poe2.re/waystone, o site que ele usa (lidos la em 20/12/2026); sem codigo la, vale o trecho daqui
SITE = {"recarga": "wn", "recuperacao": "f l", "temporal": "emp", "penetra": "tes", "fraqueza": "kn", "precisao": "cc", "enfeeble": "eble", "rapidos": "k,",
        "caos": "a ch", "gelo": "col", "fogo": "fir", "raio": "tn", "chao_gelo": "chi", "chao_fogo": "gn", "chao_raio": "cke",
        "veneno": "ois", "sangra": "nfl", "escudo": "f m", "armadura": "oure", "esquiva": "siv", "frasco": "sk", "atordoa": "bui",
        "resistencia_max": "% ma", "dano": "mage$", "vida": "fe$", "resistencia_deles": "r el", "efeitos": "pp", "quebra": "eq", "limiar": "hr", "maldicao": "ses", "tira_critico": "tak"}
# ponto de partida para quem usa lacaios; cada um muda na aba Mapas
PADRAO = {"resistencia_max": 2, "recuperacao": 2, "fraqueza": 1, "penetra": 1, "temporal": 1, "critico": 1, "dano_critico": 1}
NOMES = {l[0]: l[1] for l in LINHAS}


def _ler():
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    return {"niveis": d.get("niveis", {}), "lidas": d.get("lidas", {})}


def _gravar(d):
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def niveis(d=None):
    d = d or _ler()
    return {l[0]: d["niveis"].get(l[0], PADRAO.get(l[0], 0)) for l in LINHAS}


def mudar_nivel(codigo, nivel):
    if codigo not in NOMES or nivel not in (0, 1, 2):
        raise ValueError("Linha ou nível desconhecido.")
    d = _ler()
    d["niveis"][codigo] = nivel
    _gravar(d)


def eh_waystone(texto):
    return texto.lstrip().startswith("Item Class: Waystones")


def achar(texto):
    """Os códigos das linhas que aparecem no texto, na ordem da lista."""
    corpo = "\n".join(l for l in texto.splitlines() if not l.startswith("{"))
    t = re.sub(r"\s+", " ", re.sub(r"\([\d.\-–—]+\)", "", corpo.lower()))
    return [l[0] for l in LINHAS if l[3] in t]


def avaliar(texto):
    """No formato da triagem: {titulo, veredito, motivo, preco, mapa}."""
    cabeca = re.split(r"\n-{4,}", texto.replace("\r", ""))[0].splitlines()
    nomes = [l.strip() for l in cabeca if ":" not in l and l.strip()]
    saida = {"titulo": " · ".join(nomes) or "Waystone", "preco": "", "mapa": True}
    if re.search(r"^Unidentified\s*$", texto, re.M):
        return {**saida, "veredito": SEM_VER, "motivo": "As linhas só aparecem depois de identificar."}
    meus, achadas = niveis(), achar(texto)
    de = lambda n: [NOMES[c] for c in achadas if meus[c] == n]
    partes = [f"{rotulo}: {', '.join(quais)}." for rotulo, quais in (("Evitar", de(2)), ("Cuidado", de(1))) if quais]
    if not partes:
        partes = ["Nenhuma linha da sua lista."]
    if de(0):
        partes.append("Também tem: " + ", ".join(de(0)).lower() + ".")
    return {**saida, "veredito": EVITE if de(2) else CUIDADO if de(1) else BOM, "motivo": " ".join(partes)}


def lidas(pasta_capturas):
    """[(hora, linhas)] das Waystones copiadas. Fica guardado mesmo se o jogador apagar a lista de itens."""
    d, mudou = _ler(), False
    for caminho in glob.glob(os.path.join(pasta_capturas, "*.txt")):
        nome = os.path.basename(caminho)
        if nome in d["lidas"]:
            continue
        with open(caminho, encoding="utf-8", errors="replace") as f:
            texto = f.read()
        if eh_waystone(texto):
            d["lidas"][nome] = {"hora": os.path.getmtime(caminho), "linhas": achar(texto)}
            mudou = True
    if mudou:
        _gravar(d)
    return sorted((x["hora"], x["linhas"]) for x in d["lidas"].values())


def busca_do_bau():
    """Texto para colar na busca do baú: acende só as pedras sem nenhuma linha marcada."""
    meus = niveis()
    trechos = [SITE.get(l[0], l[3]) for l in LINHAS if meus[l[0]]]
    while trechos and len("|".join(trechos)) + 3 > LIMITE:
        trechos.pop()
    return '"!' + "|".join(trechos) + '"' if trechos else ""


def tela():
    meus = niveis()
    return {"linhas": [{"codigo": l[0], "nome": l[1], "exemplo": l[4], "nivel": meus[l[0]]} for l in LINHAS], "busca": busca_do_bau()}
