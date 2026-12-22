"""Gera builds/<nome>.md a partir dos arquivos .build (só leitura).

Lê a pasta BuildPlanner do jogo (ou outra pasta passada como argumento).
Cada guia vira um arquivo, agrupando os estágios pelo link de origem.
Builds já geradas não são apagadas se os arquivos saírem da pasta.
"""
import glob
import hashlib
import json
import os
import re
import sys
import time
import unicodedata

import caminhos

AQUI = os.path.dirname(os.path.abspath(__file__))
BUILDS = os.path.join(AQUI, "builds")
PLANNER = caminhos.planner()
GEMAS = os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)", "Data", "Gems.lua")


def nomes_de_gemas():
    """id da gema -> (nome, é suporte), tirado do Path of Building."""
    try:
        with open(GEMAS, encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return {}
    tabela = {}
    for bloco in re.split(r'\n\t\["Metadata/', texto):
        nome = re.search(r'\bname = "([^"]+)"', bloco)
        ident = re.search(r'\bgameId = "([^"]+)"', bloco)
        if nome and ident:
            tabela.setdefault(ident[1], (nome[1], 'gemType = "Support"' in bloco))
    return tabela


def slug(texto):
    ascii_ = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")


def nivel_inicial(estagio):
    m = re.search(r"\((\d+)-\d+\)", estagio["name"])
    return int(m[1]) if m else 0


def titulo_do_guia(estagios):
    """'Act I (1-15) - [1.0] Infernalist (Vaal G' -> 'Infernalist (Vaal G'."""
    for e in estagios:
        if " - [" in e["name"]:
            resto = e["name"].split(" - [", 1)[1]
            if "] " in resto:
                titulo = resto.split("] ", 1)[1].strip()
                if titulo.count("(") > titulo.count(")"):  # nome cortado pelo jogo
                    titulo = titulo.rsplit("(", 1)[0].strip()
                return titulo
    return estagios[0]["name"]


def carregar(pasta):
    guias = {}
    arquivos = glob.glob(os.path.join(glob.escape(pasta), "**", "*.build"), recursive=True)
    for caminho in sorted(arquivos, key=os.path.getmtime):  # o mais novo vence
        try:
            with open(caminho, encoding="utf-8-sig") as f:
                e = json.load(f)
            e["name"]
        except (OSError, ValueError, KeyError, TypeError):
            print("Arquivo ignorado (não consegui ler):", caminho)
            continue
        chave = e.get("link") or f"{e.get('author', '')}|{os.path.dirname(caminho)}"
        e["_data"] = os.path.getmtime(caminho)
        guias.setdefault(chave, {})[e["name"]] = e
    return {k: sorted(v.values(), key=lambda e: (nivel_inicial(e), e["name"])) for k, v in guias.items()}


def texto_da_build(chave, estagios, gemas):
    def gema(ident):
        if ident in gemas:
            return gemas[ident]
        cru = re.sub(r"^(SkillGem|SupportGem)|Player$", "", ident.rsplit("/", 1)[-1])
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", cru), "SupportGem" in ident

    primeiro = estagios[0]
    data = time.strftime("%d/%m/%Y", time.localtime(max(e["_data"] for e in estagios)))
    linhas = [f"# {titulo_do_guia(estagios)} — {primeiro.get('author', 'autor desconhecido')}", "",
              f"Fonte: {primeiro.get('link', chave)}", f"Arquivos baixados em {data}.",
              "Arquivo gerado por atualizar_build.py: não editar à mão.", ""]
    for e in estagios:
        linhas += [f"## {e['name'].split(' - [')[0]}", "", "### Itens alvo"]
        for item in e.get("inventory_slots", []):
            if item.get("unique_name"):
                descricao = f"{item['unique_name']} (único)"
            else:
                partes = item.get("additional_text", "").split("\n")
                mods = "; ".join(re.sub(r"^\d+\.\s*", "", p) for p in partes[1:])
                descricao = f"{partes[0]} — {mods or '(sem mods definidos)'}"
            niveis = item.get("level_interval")
            quando = f" (a partir do nível {niveis[0]})" if niveis and niveis[0] > 1 else ""
            linhas.append(f"- {item.get('inventory_id', '?')}: {descricao}{quando}")
        linhas += ["", "### Gemas (skill: o que vai dentro)"]
        for s in e.get("skills", []):
            dentro = [gema(x["id"])[0] for x in s.get("support_skills", [])]
            linhas.append(f"- {gema(s['id'])[0]}: {', '.join(dentro) or '—'}")
        linhas.append("")
    return "\n".join(linhas)


def atualizar(pasta=PLANNER):
    """Regenera as builds encontradas na pasta e devolve os nomes de todas as builds salvas."""
    os.makedirs(BUILDS, exist_ok=True)
    gemas = nomes_de_gemas()
    donos = {}  # link -> arquivo já existente
    for md in glob.glob(os.path.join(BUILDS, "*.md")):
        with open(md, encoding="utf-8") as f:
            m = re.search(r"^Fonte: (.+)$", f.read(), re.M)
        if m:
            donos[m[1]] = md
    for chave, estagios in carregar(pasta).items():
        fonte = estagios[0].get("link", chave)
        destino = donos.get(fonte)
        if not destino:
            nome = slug(f"{estagios[0].get('author', '')} {titulo_do_guia(estagios)}")[:50] or "build"
            destino = os.path.join(BUILDS, nome + ".md")
            if os.path.exists(destino):
                destino = destino[:-3] + "-" + hashlib.sha1(chave.encode()).hexdigest()[:6] + ".md"
        with open(destino, "w", encoding="utf-8") as f:
            f.write(texto_da_build(chave, estagios, gemas))
    return sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(BUILDS, "*.md")))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("Builds disponíveis:", ", ".join(atualizar(*sys.argv[1:2])) or "nenhuma")
