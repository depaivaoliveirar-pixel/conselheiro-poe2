"""Consulta preço no poe.ninja. Uso: py preco.py "nome em inglês" ["outro nome" ...]

Cobre moedas, fragmentos, essências, runas, gemas não lapidadas, itens únicos etc.
Não cobre item raro/mágico. Guarda as respostas em cache/ por 1 hora.
"""
import glob
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import caminhos

AQUI = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(AQUI, "cache")
BASE = "https://poe.ninja/poe2/api/economy/"
TROCA = ["Currency", "Fragments", "Abyss", "UncutGems", "LineageSupportGems", "Essences", "SoulCores",
         "Idols", "Runes", "Ritual", "Expedition", "Delirium", "Breach"]
UNICOS = ["UniqueWeapons", "UniqueArmours", "UniqueAccessories", "UniqueFlasks", "UniqueJewels", "UniqueCharms"]


def baixar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "conselheiro-poe2/1.0"})
    with urllib.request.urlopen(pedido, timeout=20) as r:
        return json.load(r)


def liga():
    """Liga do último personagem importado no PoB; senão, a liga atual do poe.ninja."""
    pasta = caminhos.pob_builds()
    for xml in sorted(glob.glob(os.path.join(pasta, "**", "*.xml"), recursive=True), key=os.path.getmtime, reverse=True):
        with open(xml, encoding="utf-8", errors="replace") as f:
            m = re.search(r'lastLeague="([^"]+)"', f.read())
        if m:
            return m[1]
    return baixar("https://poe.ninja/poe2/api/data/index-state")["economyLeagues"][0]["name"]


def categoria(nome_liga, tipo, caminho):
    arquivo = os.path.join(CACHE, f"{re.sub(r'[^A-Za-z0-9]', '', nome_liga)}-{tipo}.json")
    if os.path.exists(arquivo) and time.time() - os.path.getmtime(arquivo) < 3600:
        with open(arquivo, encoding="utf-8") as f:
            return json.load(f)
    dados = baixar(f"{BASE}{caminho}?league={urllib.parse.quote(nome_liga)}&type={tipo}")
    os.makedirs(CACHE, exist_ok=True)
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(dados, f)
    return dados


def nomes_lineage():
    """Nomes dos suportes Lineage (não saem de gema bruta: só por drop ou compra)."""
    try:
        d = categoria(liga(), "LineageSupportGems", "exchange/current/overview")
    except (OSError, ValueError):
        return set()
    return {i["name"].lower() for i in d["core"].get("items", []) + d.get("items", [])}


def consultar(buscas):
    """{liga, cambio, achados: {busca: [{nome, detalhe, exaltados, divinos}]}, falhas}."""
    nome_liga = liga()
    achados = {b: [] for b in buscas}
    falhas = []
    cambio = None
    for tipos, caminho in ((TROCA, "exchange/current/overview"), (UNICOS, "stash/current/item/overview")):
        for tipo in tipos:
            try:
                d = categoria(nome_liga, tipo, caminho)
            except (OSError, ValueError):
                falhas.append(tipo)
                continue
            exaltados = d["core"]["rates"]["exalted"]  # valor base é em divine
            cambio = cambio or exaltados
            nomes = {i["id"]: i["name"] for i in d["core"].get("items", []) + d.get("items", [])}
            for linha in d.get("lines", []):
                nome = linha.get("name") or nomes.get(linha.get("id"), "")
                for b in buscas:
                    if b.lower() in nome.lower():
                        valor = linha.get("primaryValue") or 0
                        extra = f" ({linha['baseType']})" if linha.get("baseType") else ""
                        extra += " [corrompido]" if linha.get("corrupted") else ""
                        if "listingCount" in linha:
                            extra += f" — {linha['listingCount']} anúncios"
                        onda = linha.get("sparkLine") or linha.get("sparkline") or {}
                        achados[b].append({"nome": nome, "detalhe": extra, "exaltados": valor * exaltados,
                                           "divinos": valor, "tendencia": onda.get("totalChange"),
                                           "unico": tipo in UNICOS, "base": linha.get("baseType")})
    for lista in achados.values():  # nome exato primeiro
        lista.sort(key=lambda x: (x["nome"].lower() not in [b.lower() for b in buscas], x["nome"], x["detalhe"]))
        del lista[8:]
    return {"liga": nome_liga, "cambio": cambio, "achados": achados, "falhas": falhas}


def main(buscas):
    r = consultar(buscas)
    print(f"Liga: {r['liga']} | 1 divine = {r['cambio']:.0f} exalted | fonte: poe.ninja" if r["cambio"]
          else "Não consegui falar com o poe.ninja.")
    for b, lista in r["achados"].items():
        print(f"\n{b}:")
        for x in lista:
            print(f"  {x['nome']}{x['detalhe']}: {x['exaltados']:.2f} exalted = {x['divinos']:.3f} divine")
        if not lista:
            print("  não encontrado (item raro/mágico, nome errado ou sem venda registrada)")
    if r["falhas"]:
        print("\nCategorias que não responderam:", ", ".join(r["falhas"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
