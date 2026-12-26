"""Triagem em lote: veredito rápido (sem IA) para um item copiado, pela comparação com o personagem e pelo preço.

Regras: melhora o personagem -> FICAR (ou GUARDAR se exige nível maior); senão o preço decide:
mediana acima de 3 exalted -> VENDER NO MERCADO; abaixo -> VENDER NO NPC (equipamento mágico/normal sem valor -> DESTRUIR).
"""
import re

import mercado
import preco
import raros
import waystone

LIMITE_MERCADO = 3  # exalted


def _cabeca(texto):
    bloco = re.split(r"\n-{4,}\n?", texto.replace("\r", ""))[0].splitlines()
    rar = next((l.split(":", 1)[1].strip() for l in bloco if l.startswith("Rarity:")), "")
    nomes = [l.strip() for l in bloco if ":" not in l and l.strip()]
    return rar, nomes


def _uso(texto):
    """Para que serve: as linhas de descrição que o próprio jogo escreve no item (material, moeda, fragmento)."""
    blocos = [b.strip().splitlines() for b in re.split(r"\n-{4,}\n?", texto.replace("\r", ""))][1:]
    partes = []
    for bloco in blocos:
        if not bloco or bloco[0].startswith(("Stack Size", "Requires", "Item Level", "Sockets", "Corrupted", "Note:")):
            continue
        linha = re.sub(r"\{[^}]*\}|\[[^\]|]*\|([^\]]*)\]", r"\1", " ".join(bloco)).strip()
        if linha:
            partes.append(linha)
    return " ".join(partes[:2])[:220]


def _ganho(comp):
    """(melhor nota, descrição do que melhora) entre as trocas possíveis."""
    melhor, onde = None, ""
    for t in comp.get("trocas", []):
        nota = mercado.pontos({}, comp["antes"], t["depois"])
        if melhor is None or nota > melhor:
            melhor = nota
            sobe = [r for c, r in (("fogo", "fogo"), ("gelo", "gelo"), ("raio", "raio"), ("espirito", "espírito"),
                                   ("vida", "vida"), ("escudo", "escudo"), ("dano", "dano"))
                    if t["depois"][c] > comp["antes"][c]]
            onde = ", ".join(sobe[:3])
    return melhor, onde


def triar(texto, comparar):
    """`comparar(texto)` devolve a comparação com o personagem (ou {"aviso": ...})."""
    if waystone.eh_waystone(texto):
        return waystone.avaliar(texto)
    rar, nomes = _cabeca(texto)
    nome = " ".join(nomes) if rar == "Rare" else (nomes[0] if nomes else "Item")
    saida = {"titulo": " · ".join(nomes) or "Item", "veredito": "?", "motivo": "", "preco": ""}
    if rar in ("Currency", "Gem") or "Class: Stackable" in texto[:120] or re.search(r"Class: .*(Currency|Fragment|Rune|Core|Essence|Omen|Splinter)", texto[:120]):
        saida["uso"] = _uso(texto)
    comp = comparar(texto)
    if comp.get("aviso") and "português" in comp["aviso"]:
        saida["motivo"] = comp["aviso"]
        return saida
    equipamento = not comp.get("aviso")
    if equipamento:
        nota, onde = _ganho(comp)
        if nota is not None and nota >= 3:
            if comp.get("nivel", 0) > comp.get("nivel_boneco", 0):
                saida.update(veredito="GUARDAR", motivo=f"Melhora ({onde}), mas só dá para usar no nível {comp['nivel']}.")
            else:
                saida.update(veredito="FICAR", motivo=f"Melhora o personagem: {onde}.")
            return saida
    # sem ganho: o preço decide
    mediana, fonte = None, ""
    try:
        if rar == "Rare":
            r = raros.estimar(texto)
            if r.get("mediana") is not None:
                mediana, fonte = r["mediana"], f"estimativa dos anúncios parecidos (confiança {r['confianca']})"
        elif rar != "Magic" and rar != "Normal" or not equipamento:
            achados = preco.consultar([nomes[0]])["achados"].get(nomes[0], []) if nomes else []
            exato = next((x for x in achados if x["nome"].lower() == nomes[0].lower()), None)
            if exato:
                mediana, fonte = exato["exaltados"], "poe.ninja"
    except RuntimeError as erro:  # site de troca pediu para esperar
        saida["motivo"] = str(erro)
        saida["veredito"] = "?"
        return saida
    if mediana is not None:
        saida["preco"] = f"{mediana:.1f} exalted"
        if mediana > LIMITE_MERCADO:
            saida.update(veredito="VENDER NO MERCADO", motivo=f"Sem ganho para o personagem; vale cerca de {mediana:.1f} exalted ({fonte}).")
        else:
            saida.update(veredito="VENDER NO NPC", motivo=f"Sem ganho para o personagem; vale pouco ({mediana:.1f} exalted).")
    elif rar in ("Magic", "Normal") and equipamento:
        saida.update(veredito="DESTRUIR", motivo="Equipamento comum, sem ganho para o personagem.")
    else:
        saida.update(veredito="VENDER NO NPC", motivo="Sem ganho para o personagem e sem preço encontrado.")
    return saida
