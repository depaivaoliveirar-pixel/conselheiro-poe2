"""Lista única 'O que comprar agora': itens do Mercado que mais ajudam o personagem + gemas que faltam para o guia.

Roda em segundo plano e refaz sozinha quando o personagem muda (Path of Building salvo, 'Equipei', nível novo)
ou a cada 30 min (preços). Só lê: quem compra é o jogador.
"""
import threading
import time

import boneco
import mercado
import preco
import runas

SLOTS = [l for l in mercado.CATEGORIAS if l != "Ring 2"]  # os dois anéis dão os mesmos anúncios
PAUSA = 6  # segundos entre um lugar e outro
VALIDADE = 1800  # segundos até refazer só por causa de preço
prioridades_de = lambda b: []  # o app liga aqui a função que sabe as prioridades
estado = {"assinatura": None, "feito_em": 0, "calculando": False, "itens": [], "gemas": [], "erro": "", "progresso": ""}
_trava = threading.Lock()


def assinatura(b):
    """Muda quando o personagem muda: aí a lista deixa de valer."""
    return (b["arquivo"], b["nivel"], b["vida"], b["escudo"], b["espirito_livre"],
            tuple(round(r["agora"]) for r in b["resistencias"]), tuple(i["nome"] for i in b["equipado"]),
            tuple(x["estagio"] for x in b.get("comparacao", [])))


def gemas_que_faltam(b):
    atual = next((c for c in b.get("comparacao", []) if c["estagio"] == b.get("estagio_escolhido")), None) or (b.get("comparacao") or [None])[0]
    if not atual:
        return []
    nomes = []
    for f in atual["faltas"]:
        if f["nao_tem"]:
            nomes.append((f["skill"], "habilidade"))
        nomes += [(s, "suporte") for s in f["suportes"]]
    vistos = list(dict.fromkeys(nomes))
    if not vistos:
        return []
    try:
        achados = preco.consultar([n for n, _ in vistos])["achados"]
    except Exception:
        achados = {}
    saida = []
    lineage = preco.nomes_lineage()
    for nome, tipo in vistos:
        lista = [x for x in achados.get(nome, []) if x["nome"].lower() == nome.lower()]
        melhor = min(lista, key=lambda x: x["exaltados"]) if lista else None
        saida.append({"nome": nome, "tipo": tipo, "exaltados": melhor["exaltados"] if melhor else None,
                      "lineage": nome.lower() in lineage})
    saida.sort(key=lambda x: (x["exaltados"] is None, x["exaltados"] or 0))
    return saida


ORBES = {3: "Lesser Jeweller's Orb", 4: "Greater Jeweller's Orb", 5: "Perfect Jeweller's Orb"}  # 3º, 4º e 5º encaixe de suporte


def encaixes_de(b):
    """Habilidades em que o guia usa mais suportes do que o personagem tem encaixados: qual orbe abre o encaixe e quanto custa.

    O Path of Building não diz quantos encaixes cada gema tem, só quantos suportes estão dentro; então é 'se faltar encaixe'."""
    atual = next((c for c in b.get("comparacao", []) if c["estagio"] == b.get("estagio_escolhido")), None) or (b.get("comparacao") or [None])[0]
    if not atual:
        return {"itens": [], "precos": {}}
    precos = {}
    try:
        achados = preco.consultar(list(ORBES.values()))["achados"]
        for n, lista in achados.items():
            exato = next((x for x in lista if x["nome"].lower() == n.lower()), None)
            if exato:
                precos[n] = exato["exaltados"]
    except Exception:
        pass
    itens = []
    for i, p in enumerate(atual.get("pedidos", [])):
        if p["guia"] >= 3 and p["guia"] > p["tenho"]:
            orbe = ORBES[min(p["guia"], 5)]
            itens.append({"skill": p["skill"], "guia": p["guia"], "tenho": p["tenho"], "orbe": orbe, "exaltados": precos.get(orbe), "principal": i == 0})
    return {"itens": itens, "precos": precos}


def calcular():
    b = boneco.coletar()
    sig = assinatura(b)
    itens = []
    for i, lugar in enumerate(SLOTS, 1):
        estado["progresso"] = f"Procurando {lugar} ({i}/{len(SLOTS)})…"
        if time.time() < mercado.bloqueado_ate:  # o site mandou esperar: para e tenta depois, sem insistir
            estado["erro"] = "O site de troca pediu para esperar; o app tenta de novo sozinho."
            break
        try:
            r = mercado.procurar(lugar, quantidade=10)
        except Exception as erro:  # um slot que falha não derruba a lista
            estado["erro"] = str(erro)[:120]
            continue
        time.sleep(PAUSA)  # devagar: o site de troca é do jogador também
        for x in r["achados"]:
            if x["nota"] > 0 and (x.get("nivel") or 0) <= b["nivel"]:  # não mostra o que o personagem ainda não pode vestir
                itens.append({**x, "lugar": lugar, "link": r["link"]})
    candidatos = [x for x in itens if x.get("exaltados") is not None and x.get("direta", True)]
    itens.sort(key=lambda x: -(x["nota"] / (1 + (x["exaltados"] or 0) ** 0.5)))  # ganho pesado pelo preço
    por_lugar, variados = {}, []
    for x in itens:  # no máximo 2 por lugar, para a lista não ficar toda de um item só
        por_lugar[x["lugar"]] = por_lugar.get(x["lugar"], 0) + 1
        if por_lugar[x["lugar"]] <= 2:
            variados.append(x)
    itens = variados
    estado["progresso"] = "Conferindo preço das gemas…"
    gemas = gemas_que_faltam(b)
    encaixes = encaixes_de(b)
    completo = time.time() >= mercado.bloqueado_ate and not estado["erro"]
    estado.update(assinatura=sig if completo else None, feito_em=time.time(), itens=itens[:8], candidatos=candidatos, encaixes=encaixes, gemas=gemas, erro=estado["erro"] if not itens else "",
                  prioridades=prioridades_de(b), nivel=b["nivel"], progresso="")


def atualizar(forcar=False):
    """Refaz a lista se o personagem mudou ou os preços envelheceram. Devolve sem esperar o cálculo."""
    b = boneco.coletar()
    if time.time() < mercado.bloqueado_ate:
        return
    if not forcar and estado["assinatura"] is None and time.time() - estado["feito_em"] < 600:
        return  # a última tentativa ficou incompleta: espera 10 min antes de insistir
    velha = time.time() - estado["feito_em"] > VALIDADE
    if not forcar and estado["assinatura"] == assinatura(b) and not velha:
        return
    if estado["calculando"]:
        return

    def trabalho():
        with _trava:
            estado["calculando"], estado["erro"] = True, ""
            try:
                calcular()
            except Exception as erro:
                estado["erro"] = str(erro)[:160]
            finally:
                estado["calculando"] = False

    threading.Thread(target=trabalho, daemon=True).start()


def ler():
    r = {k: estado.get(k) for k in ("feito_em", "calculando", "itens", "gemas", "encaixes", "erro", "progresso", "prioridades", "nivel")}
    if not r.get("encaixes"):
        try:
            r["encaixes"] = encaixes_de(boneco.coletar())  # não depende do site de troca
        except Exception:
            r["encaixes"] = {"itens": []}
    r["espera"] = max(0, int(mercado.bloqueado_ate - time.time()))
    return r


def _exalted_por_divine():
    achados = preco.consultar(["Divine Orb"])["achados"].get("Divine Orb", [])
    exato = next((x for x in achados if x["nome"].lower() == "divine orb"), None)
    if not exato:
        raise LookupError("Não consegui o preço do Divine Orb agora.")
    return exato["exaltados"]


def orcamento(valor, moeda="exalted"):
    """Melhor combinação (um item por lugar) que cabe no valor, pelo ganho total. Usa a lista de 'O que comprar'."""
    teto = valor * (_exalted_por_divine() if moeda == "divine" else 1)
    cands = estado.get("candidatos") or []
    encaixes = estado.get("encaixes") or encaixes_de(boneco.coletar())  # não depende do site de troca
    # 1º passo: runas que fecham resistência (baratas e de grande efeito), se couberem
    plano_runas = None
    try:
        r = runas.sugerir()
        if r.get("sugestoes") and r.get("total") is not None and r["total"] <= teto:
            plano_runas = r
    except Exception as erro:
        print("Runas no orçamento:", repr(erro))
    gasto_runas = plano_runas["total"] if plano_runas else 0
    # 2º passo: encaixes de suporte (orbes de joalheiro). Os baratos entram sempre; o 5º (caro) só até 35% do que sobrou (75% na habilidade principal, que vem primeiro)
    enc = [e for e in encaixes.get("itens", []) if e.get("exaltados") is not None]
    escolhidos_enc, gasto_enc, resto = [], 0.0, teto - gasto_runas
    for e in sorted(enc, key=lambda e: (e["exaltados"] > 5, not e["principal"], e["exaltados"])):
        limite = resto if e["exaltados"] <= 5 else resto * (0.75 if e["principal"] else 0.35) - sum(x["exaltados"] for x in escolhidos_enc if x["exaltados"] > 5)
        if e["exaltados"] <= limite and gasto_enc + e["exaltados"] <= resto:
            escolhidos_enc.append(e)
            gasto_enc += e["exaltados"]
    teto_itens = teto - gasto_runas - gasto_enc
    unidade = max(0.05, teto_itens / 4000)
    cap = int(teto_itens / unidade)
    grupos = {}
    for x in cands:
        if x["exaltados"] <= teto_itens and x["nota"] >= 1:  # ganho abaixo de 1 ponto não vale o gasto
            grupos.setdefault(x["lugar"], []).append(x)
    melhor = {0: (0.0, [])}  # gasto (em unidades) -> (ganho, escolhidos)
    for lugar, lista in grupos.items():
        novo = dict(melhor)
        for gasto, (ganho, escolhidos) in melhor.items():
            for x in lista:
                g = gasto + max(1, round(x["exaltados"] / unidade))
                if g <= cap and ganho + x["nota"] > novo.get(g, (-1e9,))[0]:
                    novo[g] = (ganho + x["nota"], escolhidos + [x])
        melhor = novo
    ganho, escolhidos = max(melhor.values(), key=lambda t: t[0])
    sem_anuncios = not cands
    gasto = sum(x["exaltados"] for x in escolhidos)
    troco = teto_itens - gasto
    extras = []
    for g in sorted((g for g in estado.get("gemas") or [] if g.get("exaltados")), key=lambda g: g["exaltados"]):
        if g["exaltados"] <= troco:
            extras.append(g)
            troco -= g["exaltados"]
    escolhidos.sort(key=lambda x: -(x["nota"] / (1 + x["exaltados"])))
    return {"teto": teto, "gasto": gasto_runas + gasto_enc + gasto + sum(g["exaltados"] for g in extras), "runas": plano_runas, "encaixes": escolhidos_enc, "sem_anuncios": sem_anuncios, "sobra": troco, "ganho": ganho,
            "itens": escolhidos, "gemas": extras, "feito_em": estado.get("feito_em")}
