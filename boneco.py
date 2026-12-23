"""Raio-x do personagem atual, a partir do arquivo salvo pelo Path of Building (só leitura)."""
import glob
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import caminhos

AQUI = os.path.dirname(os.path.abspath(__file__))
POB = caminhos.pob_builds()
APELIDOS = {"Summon Spectre": "Bind Spectre"}  # nome no PoB -> nome no guia


def ato_atual():
    """Ato pela última área do log (G1_..., G2_...). None se não for área de ato."""
    log = caminhos.log_do_jogo()
    if log:
        with open(log, encoding="utf-8", errors="replace") as f:
            areas = re.findall(r'area "([^"]+)"', f.read())
        m = re.match(r"G(\d)_", areas[-1]) if areas else None
        return int(m[1]) if m else None


def mods(texto):
    ignorar = ("Rarity:", "Unique ID:", "Item Level:", "Quality:", "Sockets:", "LevelReq:", "Implicits:", "Rune:",
               "Item Class:", "Requires:", "--------")
    linhas = [re.sub(r"\{[^}]*\}", "", l).strip() for l in texto.strip().splitlines()]
    return [l for l in linhas if l and not l.startswith(ignorar)]


def ficha(lugar, texto):
    """Item equipado: raridade, nome e tipo base separados (mágico e normal têm uma linha só)."""
    m = re.search(r"Rarity:\s*(\w+)", texto)
    raridade, linhas = m[1].upper() if m else "NORMAL", mods(texto)
    nome = linhas[0] if linhas else lugar
    base = linhas[1] if raridade in ("RARE", "UNIQUE", "RELIC") and len(linhas) > 1 else nome
    soq = re.search(r"^\s*Sockets:\s*(.*)$", texto, re.M)
    return {"lugar": lugar, "raridade": raridade, "nome": nome, "base": base, "mods": linhas,
            "encaixes": len(re.findall(r"[A-Z]", soq[1])) if soq else 0,
            "runas": re.findall(r"^\s*Rune:\s*(.+?)\s*$", texto, re.M), "corrompido": bool(re.search(r"^\s*Corrupted\s*$", texto, re.M))}


EQUIPADO = os.path.join(AQUI, "equipado.json")  # pessoal: o que o app marcou como vestido (não vai no pacote)


def ler_equipado():
    try:
        with open(EQUIPADO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def gravar_equipado(dados):
    with open(EQUIPADO, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


def aplicar_equipado(r, nome, caminho):
    """Itens que o jogador marcou como "Equipei" no app valem até ele importar de novo no Path of Building."""
    todos = ler_equipado()
    marcado = todos.get(nome)
    if not marcado:
        return
    if marcado["quando"] < os.path.getmtime(caminho):  # o PoB foi salvo depois: o arquivo dele já é a verdade
        todos.pop(nome)
        gravar_equipado(todos)
        return
    soma = {}
    for lugar, e in marcado["slots"].items():
        for k, v in e["delta"].items():
            soma[k] = soma.get(k, 0) + v
        r["equipado"] = [i for i in r["equipado"] if i["lugar"] != lugar] + [ficha(lugar, e["texto"])]
    r["vida"] += soma.get("vida", 0)
    r["escudo"] += soma.get("escudo", 0)
    r["mana"] += soma.get("mana", 0)
    r["caos"] += soma.get("caos", 0)
    r["espirito"] += soma.get("espirito", 0)
    r["espirito_livre"] += soma.get("espirito", 0)
    for res, chave in zip(r["resistencias"], ("fogo", "gelo", "raio")):
        res["fim"] += soma.get(chave, 0)
        res["agora"] = min(75, res["fim"] + r["ajuste"])
    r["equipei"] = sorted(marcado["slots"])


def estagios_do_guia(nome_build):
    caminho = os.path.join(AQUI, "builds", f"{nome_build}.md")
    estagios, atual, em_gemas = {}, None, False
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                if linha.startswith("## "):
                    atual, em_gemas = linha[3:].strip(), False
                    estagios[atual] = {}
                elif linha.startswith("### "):
                    em_gemas = linha.startswith("### Gemas")
                elif em_gemas and linha.startswith("- "):
                    skill, _, dentro = linha[2:].strip().partition(": ")
                    estagios[atual].setdefault(skill, set()).update(x for x in dentro.split(", ") if x != "—")
    return estagios


def coletar(estagio=None):
    """Tudo sobre o personagem atual, em um dicionário. Usado pelo texto e pela janela."""
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    nome = dados["atual"]
    arquivo = dados.get("pob", {}).get(nome)
    caminho = os.path.join(POB, arquivo) if arquivo else None
    if not caminho or not os.path.exists(caminho):
        raise LookupError("Escolha o seu personagem em Ajustes (precisa estar salvo no Path of Building).")

    raiz = ET.parse(caminho).getroot()
    build = raiz.find("Build")
    stat = {s.get("stat"): float(s.get("value")) for s in build.findall("PlayerStat")
            if re.fullmatch(r"-?[\d.]+", s.get("value", ""))}
    nivel = int(build.get("level"))
    ato = ato_atual()
    ajuste = 60 - 10 * (ato - 1) if ato and ato <= 6 else 0
    r = {"nome": nome, "classe": build.get("ascendClassName"), "classe_base": build.get("className"), "nivel": nivel, "arquivo": arquivo,
         "horas": (time.time() - os.path.getmtime(caminho)) / 3600, "ato": ato, "ajuste": ajuste}
    r["resistencias"] = [
        {"nome": rotulo, "fim": stat.get(chave, 0), "agora": min(75, stat.get(chave, 0) + ajuste)}
        for rotulo, chave in (("Fogo", "FireResist"), ("Gelo", "ColdResist"), ("Raio", "LightningResist"))]
    r["caos"] = stat.get("ChaosResist", 0)
    r["vida"], r["escudo"], r["mana"] = (stat.get(k, 0) for k in ("Life", "EnergyShield", "Mana"))
    r["espirito"], r["espirito_livre"] = stat.get("Spirit", 0), stat.get("SpiritUnreserved", 0)
    r["armadura"], r["evasao"] = stat.get("Armour", 0), stat.get("Evasion", 0)
    r["movimento"] = round((stat.get("EffectiveMovementSpeedMod", 1) - 1) * 100)
    r["atributos"] = [{"nome": a, "tem": stat.get(a, 0), "precisa": stat.get("Req" + a, 0)}
                      for a in ("Str", "Dex", "Int")]

    itens = raiz.find("Items")
    textos = {i.get("id"): i.text or "" for i in itens.findall("Item")}
    ativo = itens.get("activeItemSet")
    conjunto = next((s for s in itens.findall("ItemSet") if s.get("id") == ativo), itens)
    r["equipado"] = [ficha(slot.get("name"), textos[slot.get("itemId")])
                     for slot in conjunto.findall("Slot") if textos.get(slot.get("itemId"))]

    aplicar_equipado(r, nome, caminho)
    tenho, r["gemas"] = {}, []
    skills = raiz.find("Skills")
    conjunto = next((s for s in skills.findall("SkillSet") if s.get("id") == skills.get("activeSkillSet")), skills)
    for skill in conjunto.findall("Skill"):
        gemas = skill.findall("Gem")
        if not gemas or not gemas[0].get("nameSpec"):
            continue
        principal = APELIDOS.get(gemas[0].get("nameSpec"), gemas[0].get("nameSpec"))
        suportes = [g.get("nameSpec") for g in gemas[1:]]
        tenho.setdefault(principal, set()).update(suportes)
        r["gemas"].append({"nome": principal, "nivel": gemas[0].get("level"), "suportes": suportes})

    estagios = estagios_do_guia(dados["personagens"].get(nome))
    escolhido = estagio or dados.get("estagio", {}).get(nome)
    nomes = [e for e in estagios if escolhido and e == escolhido] or [e for e in estagios if escolhido and e.startswith(escolhido)]
    if not nomes:
        for e in estagios:
            m = re.search(r"\((\d+)-(\d+)\)", e)
            if m and int(m[1]) <= nivel <= int(m[2]):
                nomes.append(e)
    r["estagios"], r["comparacao"] = list(estagios), []
    for e in nomes:
        faltas = []
        for skill, suportes in estagios[e].items():
            if skill not in tenho:
                faltas.append({"skill": skill, "nao_tem": True, "suportes": sorted(suportes)})
            elif suportes - tenho[skill]:
                faltas.append({"skill": skill, "nao_tem": False, "suportes": sorted(suportes - tenho[skill])})
        pedidos = [{"skill": s, "guia": min(len(sup), 5), "tenho": len(tenho.get(s, ()))} for s, sup in estagios[e].items()]  # suportes que o guia usa em cada habilidade
        r["comparacao"].append({"estagio": e, "faltas": faltas, "pedidos": pedidos,
                                "sobrando": [s for s in tenho if s not in estagios[e]]})
    return r


def main():
    try:
        r = coletar()
    except LookupError as erro:
        sys.exit(str(erro))
    print(f"# {r['nome']} — nível {r['nivel']} no arquivo, salvo há {r['horas']:.0f} h ({r['arquivo']})")
    print("\n## Defesas (teto de resistência: 75%)")
    for x in r["resistencias"]:
        agora = f" | estimado agora (ato {r['ato']}): {x['agora']:.0f}%" if r["ajuste"] else ""
        print(f"- {x['nome']}: {x['fim']:.0f}% no fim do jogo (faltam {max(0, 75 - x['fim']):.0f}){agora}")
    print(f"- Caos: {r['caos']:.0f}%")
    print(f"- Vida {r['vida']:.0f} | Escudo de energia {r['escudo']:.0f} | Mana {r['mana']:.0f}")
    print(f"- Espírito {r['espirito']:.0f}, livre {r['espirito_livre']:.0f}")
    print("- Atributos (tem/precisa): " + " | ".join(f"{a['nome']} {a['tem']:.0f}/{a['precisa']:.0f}" for a in r["atributos"]))
    print("\n## Equipado")
    for i in r["equipado"]:
        print(f"- {i['lugar']}: " + "; ".join(i["mods"]))
    print("\n## Gemas equipadas (nível da habilidade: suportes)")
    for g in r["gemas"]:
        print(f"- {g['nome']} ({g['nivel']}): {', '.join(g['suportes']) or '—'}")
    for c in r["comparacao"]:
        print(f"\n## Diferença para o guia — {c['estagio']}")
        for f in c["faltas"]:
            if f["nao_tem"]:
                aviso = " — o PoB costuma não trazer essa; confirmar com ele" if f["skill"] == "Demon Magus" else ""
                print(f"- NÃO TEM {f['skill']} (suportes: {', '.join(f['suportes']) or '—'}){aviso}")
            else:
                print(f"- {f['skill']}: faltam {', '.join(f['suportes'])}")
        if c["sobrando"]:
            print("- Usa e o guia não lista:", ", ".join(c["sobrando"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
