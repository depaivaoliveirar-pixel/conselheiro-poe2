"""Árvore de passivas: compara o que o personagem tem (arquivo do Path of Building) com o guia (arquivos .build).

Só leitura. Os nomes vêm da árvore que acompanha o Path of Building (pasta TreeData).
O guia usa nomes internos antigos das passivas; eles são ligados ao número da passiva pelas árvores
das versões anteriores que o Path of Building também guarda.
"""
import json
import math
import os
import re
import xml.etree.ElementTree as ET

import atualizar_build
import boneco
import caminhos
import imagens

AQUI = os.path.dirname(os.path.abspath(__file__))
ARVORES = os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)", "TreeData")
_cache = {}


def _ler_arvore(versao):
    caminho = os.path.join(ARVORES, versao, "tree.lua")
    try:
        with open(caminho, encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return {}
    corpo = texto[texto.find("\n\tnodes={"):]
    pedacos = re.split(r"\n\t\t\[(\d+)\]=\{", corpo)
    nos = {}
    for k in range(1, len(pedacos), 2):
        b = pedacos[k + 1]
        nome = re.search(r'\n\t\t\tname="([^"]*)"', b)
        sid = re.search(r'stringId="([^"]+)"', b)
        efeitos = []
        if "\n\t\t\tstats={" in b:
            efeitos = re.findall(r'\[\d+\]="([^"]+)"', b.split("\n\t\t\tstats={", 1)[1].split("\n\t\t\t}", 1)[0])
        nos[int(pedacos[k])] = {
            "nome": nome[1] if nome else "?", "sid": sid[1] if sid else None, "efeitos": efeitos,
            "marco": "isKeystone=true" in b and "chave" or "isNotable=true" in b and "notavel" or "",
            "atributo": "isAttribute=true" in b, "inicio": "isAscendancyStart=true" in b or "classesStart" in b,
            "ascendencia": bool(re.search(r"ascendancyName=", b)),
        }
    return nos


def arvore():
    """(nós da árvore atual por número, nome interno -> número)."""
    if "nos" not in _cache:
        versoes = sorted((v for v in os.listdir(ARVORES) if re.fullmatch(r"\d+_\d+", v)),
                         key=lambda v: tuple(map(int, v.split("_")))) if os.path.isdir(ARVORES) else []
        if not versoes:
            raise LookupError("Não achei a árvore do Path of Building (pasta TreeData).")
        atual = _ler_arvore(versoes[-1])
        ligacao = {}
        for v in versoes:  # as mais novas por último: vencem
            for numero, no in (atual if v == versoes[-1] else _ler_arvore(v)).items():
                if no["sid"]:
                    ligacao[no["sid"]] = numero
        _cache["nos"], _cache["ligacao"] = atual, ligacao
    return _cache["nos"], _cache["ligacao"]


def _estagios_do_guia(nome_build):
    """{título do estágio: [números das passivas, na ordem do guia]} + quantos nomes não achei."""
    fonte = None
    try:
        with open(os.path.join(AQUI, "builds", f"{nome_build}.md"), encoding="utf-8") as f:
            fonte = re.search(r"^Fonte: (.+)$", f.read(), re.M)
    except OSError:
        pass
    nos, ligacao = arvore()
    for chave, estagios in atualizar_build.carregar(atualizar_build.PLANNER).items():
        link = estagios[0].get("link", chave)
        if fonte and link != fonte[1]:
            continue
        saida, sem_nome = {}, {}
        for e in estagios:
            numeros = []
            titulo = e["name"].split(" - [")[0]
            for p in e.get("passives", []):
                n = ligacao.get(p["id"])
                if n in nos:
                    numeros.append(n)
                else:
                    sem_nome[titulo] = sem_nome.get(titulo, 0) + 1
            saida[titulo] = numeros
        return saida, sem_nome
    return {}, {}


def _no_do_personagem(caminho):
    raiz = ET.parse(caminho).getroot()
    arv = raiz.find("Tree")
    specs = arv.findall("Spec")
    ativo = int(arv.get("activeSpec", "1")) - 1
    spec = specs[ativo] if 0 <= ativo < len(specs) else specs[0]
    return {int(x) for x in spec.get("nodes", "").split(",") if x.strip().isdigit()}


def _linha(no):
    return {"nome": no["nome"], "marco": no["marco"], "efeitos": no["efeitos"]}


def _resumir(numeros, nos):
    """Junta os pontos de atributo numa linha só e marca defesa."""
    itens, atributos = [], 0
    for n in numeros:
        no = nos[n]
        if no["atributo"]:
            atributos += 1
            continue
        l = _linha(no)
        proprios = [x for x in no["efeitos"] if not x.startswith("Minions")]  # defesa dos lacaios não é a sua
        l["defesa"] = bool(re.search(r"resist|energy shield|maximum life|spirit|armour|evasion|ailment threshold", " ".join(proprios).lower()))
        l["efeitos"] = [x.replace("\\n", "; ") for x in l["efeitos"]]
        igual = next((x for x in itens if x["nome"] == l["nome"] and x["efeitos"] == l["efeitos"]), None)
        if igual:
            igual["vezes"] += 1
        else:
            l["vezes"] = 1
            itens.append(l)
    itens.sort(key=lambda l: not l["defesa"])  # defesa primeiro; dentro de cada grupo, a ordem do guia
    return itens, atributos


def guia_ordem(tenho, guia):
    """Passivas que o personagem tem e o guia não tem."""
    return sorted(tenho - set(guia))


def coletar(estagio=None):
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    nome = dados["atual"]
    arquivo = dados.get("pob", {}).get(nome)
    caminho = os.path.join(boneco.POB, arquivo) if arquivo else None
    if not caminho or not os.path.exists(caminho):
        raise LookupError("Escolha o seu personagem em Ajustes (precisa estar salvo no Path of Building).")
    nos, _ = arvore()
    tenho = {n for n in _no_do_personagem(caminho) if n in nos and not nos[n]["inicio"]}
    guias, sem_nome = _estagios_do_guia(dados["personagens"].get(nome))
    r = {"nome": nome, "gastos": len(tenho), "horas": (__import__("time").time() - os.path.getmtime(caminho)) / 3600,
         "estagios": list(guias)}
    if not guias:
        r["erro"] = "Não achei as passivas do guia (arquivos .build). Baixe o guia de novo no site."
        return r
    nivel = int(ET.parse(caminho).getroot().find("Build").get("level"))
    escolhido = estagio or dados.get("estagio", {}).get(nome)
    alvo = [e for e in guias if escolhido and e == escolhido] or [e for e in guias if escolhido and e.startswith(escolhido)]
    if not alvo:
        alvo = [e for e in guias if (m := re.search(r"\((\d+)-(\d+)\)", e)) and int(m[1]) <= nivel <= int(m[2])]
    ordem = list(guias)
    r["comparacao"] = []
    for e in alvo:
        guia = guias[e]
        faltam, atributos = _resumir([n for n in guia if n not in tenho], nos)
        # o que o próximo estágio acrescenta (sem repetir o que já falta aqui)
        proximo = None
        if "Endgame" not in e:
            seguintes = ordem[ordem.index(e) + 1:]
            if seguintes:
                p = seguintes[0]
                novos = [n for n in guias[p] if n not in tenho and n not in guia]
                f2, a2 = _resumir(novos, nos)
                proximo = {"estagio": p, "faltam": f2, "atributos": a2}
        sobrando, atributos_sobrando = _resumir([n for n in guia_ordem(tenho, guia)], nos)
        r["comparacao"].append({"estagio": e, "total": len(guia), "tem": len(set(guia) & tenho),
                                "faltam": faltam, "atributos": atributos, "sem_nome": sem_nome.get(e, 0), "proximo": proximo,
                                "sobrando": sobrando, "atributos_sobrando": atributos_sobrando,
                                "faltam_total": sum(l["vezes"] for l in faltam), "escolhido": e == (escolhido or e)})
    return r


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    d = coletar(*sys.argv[1:2])
    print(f"{d['nome']}: {d['gastos']} pontos gastos (aprox.); ")
    for c in d.get("comparacao", []):
        print(f"\n{c['estagio']}: tem {c['tem']} de {c['total']}; faltam {len(c['faltam'])} + {c['atributos']} de atributo; fora do guia: {len(c['sobrando'])}")
        for l in c["faltam"][:12]:
            print("  -", l["nome"], "[defesa]" if l["defesa"] else "", "|", "; ".join(l["efeitos"])[:70])
        if c["proximo"]:
            print("  próximo:", c["proximo"]["estagio"], len(c["proximo"]["faltam"]), "novas")
        print("  fora do guia:", [l["nome"] for l in c["sobrando"]][:8])


# ---------- desenho da árvore ----------
_geo = {}


def _geometria():
    """Posição de cada passiva e as ligações entre elas (da árvore do Path of Building)."""
    if "g" in _geo:
        return _geo["g"]
    versoes = sorted((v for v in os.listdir(ARVORES) if re.fullmatch(r"\d+_\d+", v)), key=lambda v: tuple(map(int, v.split("_"))))
    with open(os.path.join(ARVORES, versoes[-1], "tree.lua"), encoding="utf-8") as f:
        t = f.read()

    def lista(nome):
        i = t.find(nome + "={")
        fim = t.find("\n\t\t}", i)
        return [float(x) for x in re.findall(r"\]=(-?[\d.]+)", t[i:fim])]

    raios = lista("orbitRadii")
    angulos = {}
    i = t.find("orbitAnglesByOrbit={")
    bloco = t[i:t.find("\n\t\t},\n", i)]
    for m in re.finditer(r"\n\t\t\t\[(\d+)\]=\{(.*?)\n\t\t\t\}", bloco, re.S):
        angulos[int(m[1])] = [float(x) for x in re.findall(r"\]=(-?[\d.eE+-]+)", m[2])]
    grupos = {}
    for m in re.finditer(r"\n\t\t\[(\d+)\]=\{\n\t\t\tnodes=\{.*?\n\t\t\tx=(-?[\d.]+),\n\t\t\ty=(-?[\d.]+)\n", t[t.find("\n\tgroups={"):t.find("\n\tnodes={")], re.S):
        grupos[int(m[1])] = (float(m[2]), float(m[3]))
    corpo = t[t.find("\n\tnodes={"):]
    pedacos = re.split(r"\n\t\t\[(\d+)\]=\{", corpo)
    nos, ligacoes = {}, set()
    for k in range(1, len(pedacos), 2):
        b = pedacos[k + 1]
        nid = int(pedacos[k])
        g = re.search(r"\n\t\t\tgroup=(\d+)", b)
        orb = re.search(r"\n\t\t\torbit=(-?\d+)", b)
        idx = re.search(r"\n\t\t\torbitIndex=(\d+)", b)
        if not (g and orb and idx) or int(g[1]) not in grupos:
            continue
        o = int(orb[1])
        if o < 0 or o >= len(raios):
            continue
        lista_ang = angulos.get(o + 1)
        ang = lista_ang[int(idx[1])] if lista_ang and int(idx[1]) < len(lista_ang) else 0.0
        gx, gy = grupos[int(g[1])]
        x, y = gx + math.sin(ang) * raios[o], gy - math.cos(ang) * raios[o]
        asc = re.search(r'ascendancyName="([^"]+)"', b)
        nos[nid] = (round(x), round(y), asc[1] if asc else "")
        conexoes = b.split("connections={", 1)[1].split("\n\t\t\t}", 1)[0] if "connections={" in b else ""
        for c in re.findall(r"id=(\d+)", conexoes):
            ligacoes.add((min(nid, int(c)), max(nid, int(c))))
    _geo["g"] = (nos, sorted(ligacoes))
    return _geo["g"]


def arquivo_marcas():
    return os.path.join(AQUI, "passivas_marcadas.json")


def ler_marcas(nome):
    try:
        with open(arquivo_marcas(), encoding="utf-8") as f:
            return set(json.load(f).get(nome, []))
    except (OSError, ValueError):
        return set()


def alternar_marca(nome, no):
    try:
        with open(arquivo_marcas(), encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        dados = {}
    marcas = set(dados.get(nome, []))
    marcas ^= {int(no)}
    dados[nome] = sorted(marcas)
    with open(arquivo_marcas(), "w", encoding="utf-8") as f:
        json.dump(dados, f)
    return sorted(marcas)


RAIO_CENTRO = 1300  # o miolo vazio da árvore (a passiva comum mais próxima fica a ~1440 do centro)


def _ao_centro(nos):
    """O Path of Building guarda a ascensão num canto, fora da árvore; o jogo a mostra no meio."""
    if not nos:
        return
    cx = (min(s[1] for s in nos) + max(s[1] for s in nos)) / 2
    cy = (min(s[2] for s in nos) + max(s[2] for s in nos)) / 2
    escala = min(1.0, (RAIO_CENTRO - 150) / max(1.0, max(math.hypot(s[1] - cx, s[2] - cy) for s in nos)))
    for s in nos:
        s[1], s[2] = round((s[1] - cx) * escala), round((s[2] - cy) * escala)


def desenho(estagio=None):
    """Tudo para a janela desenhar a árvore: posições fixas + estado de cada passiva."""
    nos_geo, ligacoes = _geometria()
    nos, _ = arvore()
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    nome = dados["atual"]
    arquivo = dados.get("pob", {}).get(nome)
    caminho = os.path.join(boneco.POB, arquivo) if arquivo else None
    if not caminho or not os.path.exists(caminho):
        raise LookupError("Escolha o seu personagem em Ajustes (precisa estar salvo no Path of Building).")
    raiz = ET.parse(caminho).getroot()
    ascendencia = raiz.find("Build").get("ascendClassName") or ""
    tenho = {n for n in _no_do_personagem(caminho) if n in nos and not nos[n]["inicio"]}
    guias, _ = _estagios_do_guia(dados["personagens"].get(nome))
    escolhido = estagio or dados.get("estagio", {}).get(nome) or ""
    alvo = next((e for e in guias if escolhido and e == escolhido), None) or next((e for e in guias if escolhido and e.startswith(escolhido)), None)
    guia = set(guias.get(alvo, []))
    marcas = ler_marcas(nome) - tenho  # o que o Path of Building já trouxe sai da lista de marcas
    saida = []
    for n, (x, y, asc) in nos_geo.items():
        if asc and asc != ascendencia:
            continue
        no = nos.get(n)
        if not no:
            continue
        saida.append([n, x, y, no["nome"], no["marco"] or ("a" if no["atributo"] else ""), "; ".join(no["efeitos"]).replace("\\n", "; "),
                      "t" if n in tenho else "m" if n in marcas else "", 1 if n in guia else 0, 1 if no["inicio"] else 0, 1 if asc else 0])
    _ao_centro([s for s in saida if s[9]])
    validos = {s[0] for s in saida}
    arte = {"equipado": [], "classe": ascendencia, "classe_base": raiz.find("Build").get("className")}
    imagens.ilustrar(arte)
    return {"nome": nome, "fundo": arte["cena"], "raio": RAIO_CENTRO, "estagio": alvo, "estagios": list(guias), "nos": saida,
            "ligacoes": [[a, b] for a, b in ligacoes if a in validos and b in validos],
            "horas": (__import__("time").time() - os.path.getmtime(caminho)) / 3600}
