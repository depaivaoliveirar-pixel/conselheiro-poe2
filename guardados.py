"""Itens guardados e combinações de dois itens vestidos ao mesmo tempo (anel + anel, anel + amuleto...).

O jogador marca "Guardar" num item copiado; o app lembra e testa, com o motor do Path of Building,
cada par de guardados no personagem atual. Só lê: quem veste é o jogador.
"""
import json
import os
import re
import time

import boneco
import mercado
from pob_motor import motor

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(AQUI, "guardados.json")
MAXIMO = 14  # 91 pares: cada par é uma conta do motor
_cache = {}


def _ler():
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _gravar(dados):
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


def _titulo(texto):
    bloco = re.split(r"\n-{4,}\n?", texto.replace("\r", ""))[0].splitlines()
    nomes = [l.strip() for l in bloco if ":" not in l and l.strip()]
    return " · ".join(nomes) or "Item"


def listar():
    nome = boneco.coletar()["nome"]
    return [{"id": g["id"], "titulo": g["titulo"], "quando": g["quando"], "auto": g.get("auto", False)} for g in _ler().get(nome, [])]


def guardar(texto, auto=False):
    nome = boneco.coletar()["nome"]
    dados = _ler()
    lista = dados.setdefault(nome, [])
    titulo = _titulo(texto)
    if any(g["texto"].strip() == texto.strip() for g in lista):
        return {"aviso": "Esse item já está guardado."}
    if len(lista) >= MAXIMO:
        return {"aviso": f"Já são {MAXIMO} itens guardados. Remova algum para guardar outro."}
    lista.append({"id": str(int(time.time() * 1000)), "titulo": titulo, "texto": texto.strip(), "quando": time.time(), "auto": auto})
    _gravar(dados)
    return {"ok": True, "titulo": titulo}


def remover(id_):
    nome = boneco.coletar()["nome"]
    dados = _ler()
    dados[nome] = [g for g in dados.get(nome, []) if g["id"] != id_]
    _gravar(dados)
    return {"ok": True}


def _resumo(antes, depois):
    mudou = []
    for c, rot in (("fogo", "fogo"), ("gelo", "gelo"), ("raio", "raio"), ("vida", "vida"), ("escudo", "escudo de energia"), ("espirito", "espírito"), ("caos", "caos")):
        d = depois[c] - antes[c]
        if abs(d) >= 1:
            mudou.append({"nome": rot, "de": round(antes[c]), "para": round(depois[c])})
    fecha = [m["nome"] for m in mudou if m["nome"] in ("fogo", "gelo", "raio") and m["para"] >= 75 > m["de"]]
    dano = round(100 * (depois["dano"] - antes["dano"]) / antes["dano"], 1) if antes["dano"] else 0
    return mudou, fecha, dano


def com_guardados(texto, traduzir=lambda t: t):
    """Item novo + cada guardado, vestidos juntos. Devolve o melhor par (ou None) para avisar: 'junto com X vale usar'."""
    b = boneco.coletar()
    itens = [g for g in _ler().get(b["nome"], []) if g["texto"].strip() != texto.strip()]
    if not itens:
        return None
    r = motor.combinar(os.path.join(boneco.POB, b["arquivo"]), [traduzir(texto)] + [traduzir(g["texto"]) for g in itens], so_o_primeiro=True)
    antes = mercado.ajustar(r["antes"], b)
    melhor = None
    for p in r["pares"]:
        if p.get("erro"):
            continue
        depois = mercado.ajustar(p["depois"], b)
        nota = mercado.pontos(b, antes, depois) - mercado.pontos(b, antes, mercado.ajustar(p["so_b"], b))  # o que o item NOVO acrescenta ao guardado
        if melhor is None or nota > melhor["nota"]:
            mudou, fecha, dano = _resumo(antes, depois)
            melhor = {"guardado": itens[p["b"] - 1]["titulo"], "lugares": p["lugares"], "nota": nota, "mudou": mudou, "fecha": fecha, "dano": dano}
    return melhor


def combinacoes(traduzir=lambda t: t):
    """Melhores pares dos itens guardados, pela nota de ganho no personagem atual."""
    b = boneco.coletar()
    itens = _ler().get(b["nome"], [])
    if len(itens) < 2:
        return {"guardados": len(itens), "pares": [], "aviso": "Guarde pelo menos 2 itens para eu testar juntos."}
    chave = (b["arquivo"], b["nivel"], tuple(g["id"] for g in itens), os.path.getmtime(os.path.join(boneco.POB, b["arquivo"])))
    if _cache.get("chave") == chave:
        return _cache["valor"]
    r = motor.combinar(os.path.join(boneco.POB, b["arquivo"]), [traduzir(g["texto"]) for g in itens])
    antes = mercado.ajustar(r["antes"], b)
    pares = []
    for p in r["pares"]:
        if p.get("erro"):
            continue
        depois = mercado.ajustar(p["depois"], b)
        nota = mercado.pontos(b, antes, depois)
        mudou, fecha, dano = _resumo(antes, depois)
        pares.append({"a": itens[p["a"]]["titulo"], "b": itens[p["b"]]["titulo"], "lugares": p["lugares"], "nota": nota, "mudou": mudou,
                      "fecha": fecha, "dano": dano})
    pares.sort(key=lambda x: -x["nota"])
    valor = {"guardados": len(itens), "pares": pares[:8]}
    _cache.update(chave=chave, valor=valor)
    return valor
