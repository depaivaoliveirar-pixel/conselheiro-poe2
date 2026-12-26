"""Diário de mapas e mortes, lido do Client.txt (o log que o próprio jogo escreve). Só leitura.

O log diz em que área o personagem entrou e quando morreu; não diz do que morreu. Jogo em inglês.
"""
import json
import os
import re

import time

import caminhos
import waystone

AQUI = os.path.dirname(os.path.abspath(__file__))
AREA = re.compile(r'^(\d{4}/\d\d/\d\d \d\d:\d\d).*Generating level (\d+) area "([^"]+)" with seed (\d+)')
MORTE = re.compile(r"^\d{4}/\d\d/\d\d .*\] : (.+?) has been slain\.\s*$")
NIVEL = re.compile(r"^\d{4}/\d\d/\d\d .*\] : (.+?) \([^)]+\) is now level \d+")
LIMITE = 60  # mapas mostrados na tela
_cache = {"chave": None, "dados": None}


def meus_personagens():
    """Nomes dos personagens da pessoa: o log também registra a morte de quem está no grupo."""
    try:
        with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        return set()
    nomes = {dados.get("atual"), *dados.get("personagens", {}), *dados.get("pob", {})}
    return {n for n in nomes if n}


def nome_do_mapa(area):
    """"MapUberBoss_FallenStar" vira "Uber Boss Fallen Star"."""
    nome = re.sub(r"^Map", "", area).replace("_", " ")
    nome = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", nome)
    return re.sub(r" \d+$", "", nome)


def ler(linhas, nomes):
    """Cada mapa aberto (área + semente) conta uma vez, mesmo entrando nele várias vezes.

    Se nenhum dos nomes conhecidos aparece no log (o arquivo do PoB pode ter outro nome que o personagem),
    conta todas as mortes e avisa em "todas".
    """
    mapas, atual, mortes, vistos = {}, None, [], set()
    for linha in linhas:
        area = AREA.match(linha)
        if area:
            quando, nivel, codigo, semente = area.groups()
            if codigo.startswith("Map") and not codigo.startswith("MapHideout"):
                atual = mapas.setdefault((codigo, semente), {"quando": quando, "nivel": int(nivel),
                                                             "nome": nome_do_mapa(codigo), "mortes": 0})
            else:
                atual = None
            continue
        morte = MORTE.match(linha)
        if morte:
            mortes.append((morte.group(1), atual))
            vistos.add(morte.group(1))
            continue
        nivel_novo = NIVEL.match(linha)
        if nivel_novo:
            vistos.add(nivel_novo.group(1))
    todas, fora = not (nomes & vistos), 0
    for nome, mapa in mortes:
        if todas or nome in nomes:
            if mapa:
                mapa["mortes"] += 1
            else:
                fora += 1
    return list(mapas.values()), fora, todas and bool(mortes)


def resumo(mapas, fora):
    por_nome = {}
    for m in mapas:
        p = por_nome.setdefault(m["nome"], {"nome": m["nome"], "vezes": 0, "mortes": 0})
        p["vezes"] += 1
        p["mortes"] += m["mortes"]
    piores = sorted((p for p in por_nome.values() if p["mortes"]), key=lambda p: (-p["mortes"], p["vezes"]))[:5]
    recentes = mapas[-20:]
    return {"total": len(mapas), "mortes": sum(m["mortes"] for m in mapas), "fora": fora,
            "sem_morrer": sum(1 for m in recentes if not m["mortes"]), "recentes": len(recentes),
            "piores": piores, "mapas": mapas[::-1][:LIMITE]}


def juntar(mapas, pedras):
    """Liga cada Waystone copiada ao primeiro mapa aberto depois dela (até 30 minutos) e soma mortes por linha."""
    linhas, livres = {}, list(pedras)
    for m in mapas:  # do mais antigo para o mais novo
        inicio = time.mktime(time.strptime(m["quando"], "%Y/%m/%d %H:%M")) + 59
        antes = [p for p in livres if inicio - waystone.VALE <= p[0] <= inicio]
        m["pedra"] = None
        if not antes:
            continue
        livres = [p for p in livres if p[0] > antes[-1][0]]
        m["pedra"] = [waystone.NOMES.get(c, c) for c in antes[-1][1]]
        for nome in m["pedra"]:
            x = linhas.setdefault(nome, {"nome": nome, "mapas": 0, "mortes": 0})
            x["mapas"] += 1
            x["mortes"] += m["mortes"]
    return sorted((x for x in linhas.values() if x["mortes"]), key=lambda x: -x["mortes"] / x["mapas"])[:8]


def coletar(pasta_capturas=None):
    log = caminhos.log_do_jogo()
    if not log:
        return {"erro": "Não achei o log do jogo neste PC."}
    nomes = meus_personagens()
    estado = os.stat(log)
    chave = (log, estado.st_size, estado.st_mtime, tuple(sorted(nomes)))
    if _cache["chave"] != chave:
        with open(log, encoding="utf-8", errors="replace") as f:
            _cache.update(chave=chave, dados=ler(f, nomes))
    abertos, fora, todas = _cache["dados"]
    abertos = [dict(m) for m in abertos]
    por_linha = juntar(abertos, waystone.lidas(pasta_capturas)) if pasta_capturas else []
    return {**resumo(abertos, fora), "por_linha": por_linha, "todas": todas}
