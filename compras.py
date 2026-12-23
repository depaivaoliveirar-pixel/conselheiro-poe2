"""Lista única 'O que comprar agora': itens do Mercado que mais ajudam o personagem + gemas que faltam para o guia.

Roda em segundo plano e refaz sozinha quando o personagem muda (Path of Building salvo, 'Equipei', nível novo)
ou a cada 30 min (preços). Só lê: quem compra é o jogador.
"""
import threading
import time

import boneco
import mercado
import preco

SLOTS = [l for l in mercado.CATEGORIAS if l != "Ring 2"]  # os dois anéis dão os mesmos anúncios
PAUSA = 6  # segundos entre um lugar e outro
VALIDADE = 1800  # segundos até refazer só por causa de preço
prioridades_de = lambda b: []  # o app liga aqui a função que sabe as prioridades
estado = {"assinatura": None, "feito_em": 0, "calculando": False, "itens": [], "gemas": [], "erro": "", "progresso": ""}
_trava = threading.Lock()


def assinatura(b):
    """Muda quando o personagem muda: aí a lista deixa de valer."""
    return (b["arquivo"], b["nivel"], b["vida"], b["escudo"], b["espirito_livre"],
            tuple(round(r["agora"]) for r in b["resistencias"]), tuple(i["nome"] for i in b["equipado"]))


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
    itens.sort(key=lambda x: -(x["nota"] / (1 + (x["exaltados"] or 0) ** 0.5)))  # ganho pesado pelo preço
    por_lugar, variados = {}, []
    for x in itens:  # no máximo 2 por lugar, para a lista não ficar toda de um item só
        por_lugar[x["lugar"]] = por_lugar.get(x["lugar"], 0) + 1
        if por_lugar[x["lugar"]] <= 2:
            variados.append(x)
    itens = variados
    estado["progresso"] = "Conferindo preço das gemas…"
    gemas = gemas_que_faltam(b)
    completo = time.time() >= mercado.bloqueado_ate and not estado["erro"]
    estado.update(assinatura=sig if completo else None, feito_em=time.time(), itens=itens[:8], gemas=gemas, erro=estado["erro"] if not itens else "",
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
    r = {k: estado.get(k) for k in ("feito_em", "calculando", "itens", "gemas", "erro", "progresso", "prioridades", "nivel")}
    r["espera"] = max(0, int(mercado.bloqueado_ate - time.time()))
    return r
