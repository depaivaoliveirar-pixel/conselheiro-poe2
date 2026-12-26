"""Guia do atlas: o caminho principal, a ordem dos pontos e a dica do próximo passo.

O app não lê o atlas do jogo: quem marca o que já fez é o jogador (atlas.json, pessoal).
Ordem tirada de guias da comunidade para a versão 1.0 (dezembro de 2026): Overgear (caminho),
ConquestCapped (pontos) e RaidDex (os seis começos). Pode mudar a cada atualização do jogo.
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(AQUI, "atlas.json")

# (código, o que fazer, Waystone, dica)
CAMINHO = [
    ("torre", "Primeira Precursor Tower e a Ancient Gateway", "Waystone tier 1 a 5",
     "A torre revela a área em volta e a Fortaleza. Passe do tier 5 só com fogo, gelo e raio no teto."),
    ("gateways", "Gateways do Oeste e do Leste", "Waystone tier 5 ou mais", "Abrem os pontos Mutating Monsters e Adaptive Biology."),
    ("enigma", "As duas Enigma Chambers (Count Geonor e Doryani)", "Waystone tier 10 ou mais",
     "Faça a do Oeste primeiro: a do Leste (Doryani) é mais difícil."),
    ("ash", "Arbiter of Ash, no Burning Monolith", "Waystone tier 11 ou mais",
     "Entre só quando mapas de tier 11 e 12 estiverem tranquilos."),
    ("halls", "Patriarch Halls e Matriarch Halls", "Waystone tier 15 ou mais", "Dá para falhar: entre só com o tier 15 estável."),
    ("divinity", "Arbiter of Divinity, na Origin Tower", "depois dos Halls", "Fecha o caminho principal."),
]

# (código, quando, pontos da árvore principal, na ordem)
PONTOS = [
    ("p1", "Desde o começo (pontos 1 a 10)",
     ["Fellow Outcasts", "Serle's Legacy", "Energised Runes", "Eons of Domination", "Edict's Aftermath",
      "Multi-Dimensional Lattice", "Eons of Escalation", "Scattered Relics", "Seasonal Blessing", "Eons of Contamination"]),
    ("extra", "Outros caminhos de começo (opcionais): Caches dá baús fortes; Delwyn dá espíritos Azmeri",
     ["Treasured Caches", "Delwyn's Tracking"]),
    ("p2", "Depois de uma Gateway (11 a 15)",
     ["Swamp Adept", "Mutating Monsters", "Grass Adept", "Adaptive Biology", "The Journey Ahead (opção Pack Size)"]),
    ("p3", "Depois do Arbiter of Ash (16 a 26)",
     ["Evolving Throngs", "Curious Spirits", "Overlord's Influence", "Healing the Land", "Environment of the Exceptional",
      "A Mastery do bioma que você mais joga", "Civil Turmoil", "Spires of the Precursors", "History of the Precursors",
      "Civil Contentment", "Precursor Influence"]),
    ("p4", "Depois dos Halls (27 a 30)", ["Adversary's Hoard", "Matriarch's Power", "Divine Power", "Patriarch's Power"]),
]

CUIDADOS = [
    "Pontos da árvore principal só vêm das missões e dos mapas com ícone dentro da Fortaleza.",
    "Evite cedo: Desert Adept, e as opções que deixam os monstros mais fortes.",
    "Breach, Delirium, Ritual, Expedition e Abyss têm árvores próprias: escolha uma ou duas.",
]


def _feitos():
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            return set(json.load(f).get("feitos", []))
    except (OSError, ValueError, AttributeError):
        return set()


def codigos():
    return [c[0] for c in CAMINHO] + [f"{g}:{n}" for g, _, nomes in PONTOS for n in nomes]


def marcar(codigo, feito):
    if codigo not in codigos():
        raise ValueError("Item desconhecido.")
    feitos = _feitos()
    feitos.add(codigo) if feito else feitos.discard(codigo)
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        json.dump({"feitos": sorted(feitos)}, f, ensure_ascii=False, indent=1)


def dicas(feitos, resistencias=None, mapas=None):
    """O que fazer agora. `resistencias` vem do personagem e `mapas` do diário de mortes (os dois opcionais)."""
    saida = []
    passo = next((c for c in CAMINHO if c[0] not in feitos), None)
    saida.append(f"Próximo passo: {passo[1]} ({passo[2]}). {passo[3]}" if passo
                 else "Caminho principal completo. Agora é escolher o conteúdo que você mais gosta de fazer.")
    faltam = [n for g, _, nomes in PONTOS if g != "extra" for n in nomes if f"{g}:{n}" not in feitos]
    if faltam:
        saida.append("Próximos pontos do atlas: " + ", ".join(faltam[:3]) + ".")
    baixas = [f"{r['nome'].lower()} {r['agora']:.0f}%" for r in resistencias or [] if r["agora"] < 75]
    if baixas:
        saida.append(f"Antes de subir de tier, feche as resistências: {', '.join(baixas)} (o teto é 75%).")
    ultimos = (mapas or [])[:10]
    mortes = sum(m["mortes"] for m in ultimos)
    if len(ultimos) >= 5 and mortes >= 5:
        saida.append(f"Você morreu {mortes} vezes nos últimos {len(ultimos)} mapas: fique no mesmo tier até ficar tranquilo.")
    return saida


def tela(resistencias=None, mapas=None):
    feitos = _feitos()
    return {"dicas": dicas(feitos, resistencias, mapas), "cuidados": CUIDADOS,
            "caminho": [{"codigo": c, "nome": n, "tier": t, "dica": d, "feito": c in feitos} for c, n, t, d in CAMINHO],
            "pontos": [{"quando": q, "itens": [{"codigo": f"{g}:{n}", "nome": n, "feito": f"{g}:{n}" in feitos} for n in nomes]}
                       for g, q, nomes in PONTOS]}
