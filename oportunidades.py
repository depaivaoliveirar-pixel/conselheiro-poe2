"""Palpites de 'comprar e segurar' a partir do poe.ninja: preço, tendência de 7 dias e liquidez.

É um TESTE: cada dia que o app roda, guarda os palpites e depois confere se o preço subiu de fato.
Não vê anúncio individual de ninguém: só o preço de mercado de moedas, runas, únicos e afins.
"""
import json
import os
import time

import preco

ARQUIVO = os.path.join(preco.CACHE, "palpites.json")  # dentro de cache/: não vai no pacote
PISO = 5  # exalted: abaixo disso o ganho some na taxa e no tempo
MIN_ANUNCIOS = 5  # únicos com menos anúncios que isso não têm quem compre/venda de verdade
MIN_VOLUME = 20  # moedas, runas etc.: volume negociado mínimo (em divine) para dar para vender depois
ESTICADO = 150  # % na semana: já subiu demais, risco de comprar no topo


def coletar():
    nome_liga = preco.liga()
    itens = []
    for tipos, caminho, exchange in ((preco.TROCA, "exchange/current/overview", True), (preco.UNICOS, "stash/current/item/overview", False)):
        for tipo in tipos:
            try:
                d = preco.categoria(nome_liga, tipo, caminho)
            except (OSError, ValueError):
                continue
            taxa = d["core"]["rates"]["exalted"]
            nomes = {i["id"]: i["name"] for i in d["core"].get("items", []) + d.get("items", [])}
            for linha in d.get("lines", []):
                onda = linha.get("sparkLine") or linha.get("sparkline") or {}
                valor = (linha.get("primaryValue") or 0) * taxa
                liquidez = linha.get("volumePrimaryValue") if exchange else linha.get("listingCount")
                if valor < PISO or onda.get("totalChange") is None or not liquidez:
                    continue
                if liquidez < (MIN_VOLUME if exchange else MIN_ANUNCIOS) or linha.get("corrupted"):
                    continue
                itens.append({"nome": linha.get("name") or nomes.get(linha.get("id"), "?"), "tipo": tipo,
                              "preco": valor, "tendencia": onda["totalChange"], "liquidez": liquidez, "troca": exchange})
    return nome_liga, itens


def ler():
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"palpites": []}


def relatorio():
    nome_liga, itens = coletar()
    por_nome = {i["nome"]: i for i in itens}
    subindo = sorted((i for i in itens if 20 <= i["tendencia"] <= ESTICADO), key=lambda i: -i["tendencia"])[:12]
    esticados = sorted((i for i in itens if i["tendencia"] > ESTICADO), key=lambda i: -i["tendencia"])[:6]
    dados = ler()
    hoje = time.strftime("%Y-%m-%d")
    if subindo and not any(p["data"] == hoje for p in dados["palpites"]):  # um palpite por dia
        dados["palpites"].append({"data": hoje, "liga": nome_liga,
                                  "itens": [{"nome": i["nome"], "preco": i["preco"]} for i in subindo[:8]]})
        dados["palpites"] = dados["palpites"][-30:]
        os.makedirs(os.path.dirname(ARQUIVO), exist_ok=True)
        with open(ARQUIVO, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False)
    conferidos = []
    for p in dados["palpites"]:
        if p["data"] == hoje or p.get("liga") != nome_liga:
            continue
        mudancas = [(i["nome"], (por_nome[i["nome"]]["preco"] / i["preco"] - 1) * 100) for i in p["itens"] if i["nome"] in por_nome]
        if mudancas:
            conferidos.append({"data": p["data"], "subiram": sum(1 for _, m in mudancas if m > 0), "total": len(mudancas),
                               "media": sum(m for _, m in mudancas) / len(mudancas)})
    return {"liga": nome_liga, "subindo": subindo, "esticados": esticados, "conferidos": conferidos[-7:]}
