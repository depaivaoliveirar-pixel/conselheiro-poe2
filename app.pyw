"""Janela do Conselheiro: um servidor só deste PC (127.0.0.1) + uma janela do Edge sem barras.

Uso: pyw app.pyw            abre a janela
     py app.pyw --servidor  só o servidor (para desenvolver)
"""
import glob
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.machinery import SourceFileLoader

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
if sys.stderr is None:
    sys.stdout = sys.stderr = open(os.path.join(AQUI, "app.log"), "a", encoding="utf-8", buffering=1)

import atlas  # noqa: E402
import boneco  # noqa: E402
import caminhos  # noqa: E402
import imagens  # noqa: E402
import mapas  # noqa: E402
import memoria  # noqa: E402
import mercado  # noqa: E402
import atualizador  # noqa: E402
import compras  # noqa: E402
import passivas  # noqa: E402
import raros  # noqa: E402
import alvo  # noqa: E402
import guardados  # noqa: E402
import runas  # noqa: E402
import triagem  # noqa: E402
import waystone  # noqa: E402
import oportunidades  # noqa: E402
import preco  # noqa: E402
from pob_motor import motor  # noqa: E402
from atualizar_build import atualizar  # noqa: E402

PORTA = 8765
ENDERECO = f"http://127.0.0.1:{PORTA}/"
CAPTURAS = os.path.join(AQUI, "capturas")
CONFIG = os.path.join(AQUI, "config.json")
VIGIAS = os.path.join(AQUI, "vigias.json")  # pessoal: não vai no pacote dos amigos
DESEJOS = os.path.join(AQUI, "desejos.json")  # pessoal: não vai no pacote dos amigos
INSTRUCOES = ("Sua resposta aparece na janela de um app de jogo: português simples e curto, no máximo 6 linhas, "
              "sem tabelas, sem títulos e sem caminhos de arquivo. A PRIMEIRA linha é só o veredito, em maiúsculas, "
              "um destes: FICAR (serve agora ou serve logo, na build ou no próximo nível), DESTRUIR (sem valor para "
              "nada), VENDER NO NPC (valor baixo, só limpa a mochila) ou VENDER NO MERCADO (item que pode valer "
              "moeda de verdade). Depois, até 3 linhas com o motivo (mods que servem ou faltam, e o que melhora ou "
              "piora no personagem). Para VENDER NO MERCADO: se for único, confira o preço com 'py preco.py'; se for "
              "raro, use a estimativa de preço que vem junto da pergunta (é o piso dos anúncios parecidos, não "
              "garantia), diga o valor em exalted e a confiança, e não invente outro valor. Só recomende VENDER NO "
              "MERCADO se a mediana passar de 3 exalted; abaixo disso prefira VENDER NO NPC. "
              "Na dúvida entre FICAR e vender, prefira FICAR se o item ajuda a build ou fecha resistência.")
ultimo_pedido = time.time()
ia_ocupada = threading.Lock()


def config():
    padrao = {"ia": True, "som": True, "navegador": "padrao", "compra_direta": True}
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return {**padrao, **json.load(f)}
    except (OSError, ValueError):
        return padrao


def prioridades(b):
    lista = []
    for r in sorted(b["resistencias"], key=lambda x: x["agora"]):
        if r["agora"] < 75:
            lista.append({"titulo": f"Resistência a {r['nome'].lower()}",
                          "texto": f"Está em {r['agora']:.0f}%, o teto é 75%. Procure nos próximos itens.",
                          "grau": "alto" if r["agora"] < 30 else "medio"})
    for a in b["atributos"]:
        if a["tem"] < a["precisa"]:
            lista.append({"titulo": f"Atributo {a['nome']}", "grau": "alto",
                          "texto": f"Faltam {a['precisa'] - a['tem']:.0f} para usar o que você tem equipado."})
    faltas = b["comparacao"][0]["faltas"] if b["comparacao"] else []
    suportes = sum(len(f["suportes"]) for f in faltas if not f["nao_tem"])
    if suportes:
        lista.append({"titulo": f"{suportes} gemas de suporte faltando", "grau": "medio",
                      "texto": "São baratas e aumentam muito o dano. Veja a lista em Gemas."})
    if b["espirito_livre"] >= 30:
        lista.append({"titulo": f"{b['espirito_livre']:.0f} de espírito sem uso", "grau": "medio",
                      "texto": "Pode caber mais um espectro ou uma aura."})
    return lista


def ler_capturas(limite=12):
    lista = []
    for caminho in sorted(glob.glob(os.path.join(CAPTURAS, "*.*")), reverse=True):
        nome = os.path.basename(caminho)
        item = {"arquivo": nome, "minutos": int((time.time() - os.path.getmtime(caminho)) / 60)}
        if nome.endswith(".png"):
            item["imagem"] = True
        elif nome.endswith(".txt"):
            with open(caminho, encoding="utf-8", errors="replace") as f:
                blocos = [[l for l in bloco.strip().splitlines() if l] for bloco in re.split(r"\n-{4,}\n?", f.read())]
            cabeca = [l for l in blocos[0] if ":" not in l] if blocos else []
            item["titulo"] = " · ".join(cabeca) or "Item"
            item["linhas"] = [l for bloco in blocos[1:] for l in bloco]
            item["portugues"] = any(em_portugues(l) for l in blocos[0]) if blocos else False
            item["raro"] = bool(blocos) and "Rarity: Rare" in blocos[0]
        else:
            continue
        lista.append(item)
        if len(lista) == limite:
            break
    return lista


def pob_salvo_em():
    """Hora em que o Path of Building salvou o personagem atual (a janela recarrega os dados quando muda)."""
    try:
        with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
            dados = json.load(f)
        return os.path.getmtime(os.path.join(boneco.POB, dados["pob"][dados["atual"]]))
    except (OSError, ValueError, KeyError):
        return 0


def abrir_pob():
    """Abre o Path of Building (PoE2) para o jogador importar o personagem. Quem clica e entra no login é ele."""
    exe = os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)", "Path of Building-PoE2.exe")
    if not os.path.exists(exe):
        raise LookupError("Não achei o Path of Building (PoE2) neste PC.")
    subprocess.Popen([exe], cwd=os.path.dirname(exe))


def captura_ligada():
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenMutexW.restype = ctypes.c_void_p
    h = k.OpenMutexW(0x00100000, False, "poe2-conselheiro-captura")
    if h:
        k.CloseHandle(ctypes.c_void_p(h))
    return bool(h)


def em_portugues(texto):
    return "Raridade:" in texto or "Classe do Item:" in texto


def nomes_novos_das_bases():
    """O jogo renomeou bases (ex.: Plated Raiment virou Scholar's Raiment). O Path of Building instalado
    pode ainda não conhecer o nome novo; a lista de renomeações vem junto da atualização dele (só leio)."""
    pasta = os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)")
    achado = {}
    try:
        arq = [f for f in os.listdir(os.path.join(pasta, "Update")) if "RenamedBases" in f]
        if not arq:
            return achado
        with open(os.path.join(pasta, "Update", arq[0]), encoding="utf-8") as f:
            pares = re.findall(r'^\s*\["([^"]+)"\]\s*=\s*"([^"]+)"', f.read(), re.M)
        conhecidas = ""
        bases = os.path.join(pasta, "Data", "Bases")
        for nome in os.listdir(bases):
            with open(os.path.join(bases, nome), encoding="utf-8", errors="replace") as f:
                conhecidas += f.read()
        for antigo, novo in pares:
            if 'name = "%s"' % novo not in conhecidas and 'name = "%s"' % antigo in conhecidas:
                achado[novo] = antigo
    except OSError:
        pass
    return achado


def traduzir_bases(texto):
    texto = texto.replace("\r", "")
    cabeca, sep, resto = texto.partition("\n--------")
    for novo, antigo in nomes_novos_das_bases().items():
        cabeca = re.sub(r"(?m)^(.*?)\b%s\b" % re.escape(novo), lambda m: m.group(1) + antigo, cabeca)
    return cabeca + sep + resto


def comparar_item(texto, arquivo):
    """E se eu vestir isso? Devolve os números antes e depois, ou {"aviso": motivo}."""
    if arquivo:
        with open(os.path.join(CAPTURAS, os.path.basename(arquivo)), encoding="utf-8", errors="replace") as f:
            texto = f.read()
    ingles = "Mude o jogo para inglês, copie o item de novo (Ctrl+C) e tente outra vez."
    if em_portugues(texto):
        return {"aviso": "Esse item está em português. " + ingles}
    b = boneco.coletar()
    r = motor.comparar(os.path.join(boneco.POB, b["arquivo"]), traduzir_bases(texto.strip()))
    if r.get("erro") == "tipo":
        return {"aviso": "Só comparo equipamento. Frascos, berloques, joias e moedas ficam de fora."}
    if r.get("erro"):
        return {"aviso": "Não reconheci o item. Copie o texto inteiro dele. " + ingles}
    # mesma estimativa de resistência da tela do personagem
    r["antes"] = mercado.ajustar(r["antes"], b)
    for t in r["trocas"]:
        t["depois"] = mercado.ajustar(t["depois"], b)
    r.update(nivel_boneco=b["nivel"], horas=b["horas"], ato=b["ato"] if b["ajuste"] else None)
    return r


def marcar_equipado(arquivo, texto, lugar):
    """"Equipei": guarda o item como vestido no app (sem mexer no arquivo do Path of Building)."""
    if arquivo:
        with open(os.path.join(CAPTURAS, os.path.basename(arquivo)), encoding="utf-8", errors="replace") as f:
            texto = f.read()
    texto = texto.replace("\r", "")
    if em_portugues(texto):
        return {"aviso": "Esse item está em português. Copie de novo com o jogo em inglês."}
    b = boneco.coletar()
    r = motor.comparar(os.path.join(boneco.POB, b["arquivo"]), traduzir_bases(texto.strip()))
    troca = next((t for t in r.get("trocas", []) if t["lugar"] == lugar), None)
    if r.get("erro") or not troca:
        return {"aviso": "Não consegui calcular esse item para o lugar escolhido."}
    delta = {k: troca["depois"][k] - r["antes"][k] for k in ("vida", "escudo", "mana", "fogo", "gelo", "raio", "caos", "espirito")}
    todos = boneco.ler_equipado()
    atual = todos.get(b["nome"]) or {"slots": {}}
    atual["quando"] = time.time()
    atual["slots"][lugar] = {"texto": texto.strip(), "delta": delta}
    todos[b["nome"]] = atual
    boneco.gravar_equipado(todos)
    return {"ok": True}


def marcar_comprado(texto, lugar):
    """"Equipei" a partir de um anúncio do Mercado. Com dois anéis, o segundo vai para o outro dedo."""
    if lugar in ("Ring 1", "Ring 2"):
        b = boneco.coletar()
        ja = (boneco.ler_equipado().get(b["nome"]) or {}).get("slots", {})
        if lugar in ja:
            lugar = "Ring 2" if lugar == "Ring 1" else "Ring 1"
    return marcar_equipado(None, texto, lugar)


def situacao_setup():
    """O que o app achou neste PC e o que está escolhido, para a tela de Ajustes."""
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    atual = dados.get("atual") or ""
    guias = sorted(os.path.splitext(a)[0] for a in os.listdir(os.path.join(AQUI, "builds"))
                   if a.endswith(".md")) if os.path.isdir(os.path.join(AQUI, "builds")) else []
    return {"arquivo": dados.get("pob", {}).get(atual, ""), "guia": dados.get("personagens", {}).get(atual, ""),
            "arquivos": caminhos.arquivos_do_pob(), "guias": guias,
            "pob_instalado": os.path.exists(os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)", "lua51.dll")),
            "log": bool(caminhos.log_do_jogo())}


def escolher_personagem(arquivo, guia):
    if arquivo not in caminhos.arquivos_do_pob():
        raise ValueError("Esse arquivo não está nas builds do Path of Building.")
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    nome = os.path.splitext(os.path.basename(arquivo))[0]
    dados["atual"] = nome
    dados.setdefault("pob", {})[nome] = arquivo
    dados.setdefault("personagens", {})
    if guia:
        dados["personagens"][nome] = guia
    else:
        dados["personagens"].pop(nome, None)
    with open(os.path.join(AQUI, "personagens.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


def escolher_estagio(estagio):
    """Guarda o estágio do guia (ex.: Endgame - Life Reservation) para o app inteiro."""
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    nome = dados["atual"]
    if estagio not in boneco.estagios_do_guia(dados.get("personagens", {}).get(nome)):
        raise ValueError("Esse estágio não existe no guia escolhido.")
    dados.setdefault("estagio", {})[nome] = estagio
    with open(os.path.join(AQUI, "personagens.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    compras.estado["assinatura"], compras.estado["feito_em"] = "refazer", 0


def build_atual():
    """Nome da build do personagem atual: as listas de desejos e vigias são guardadas por build."""
    with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
        dados = json.load(f)
    atual = dados.get("atual")
    return dados.get("personagens", {}).get(atual) or atual or "sem-build"


def ler_lista(arquivo):
    """Conteúdo de um arquivo {build: lista} para a build atual."""
    try:
        with open(arquivo, encoding="utf-8") as f:
            todos = json.load(f)
    except (OSError, ValueError):
        return []
    return todos.get(build_atual(), []) if isinstance(todos, dict) else []


def gravar_lista(arquivo, lista):
    try:
        with open(arquivo, encoding="utf-8") as f:
            todos = json.load(f)
    except (OSError, ValueError):
        todos = {}
    todos = todos if isinstance(todos, dict) else {}
    todos[build_atual()] = lista
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(todos, f, ensure_ascii=False, indent=1)


def ler_desejos():
    return ler_lista(DESEJOS)


def gravar_desejos(lista):
    gravar_lista(DESEJOS, lista)


def desejos_com_preco():
    """Lista de desejos com o menor preço atual no poe.ninja (em exalted)."""
    lista = ler_desejos()
    if not lista:
        return {"itens": []}
    r = preco.consultar([d["nome"] for d in lista])
    itens = []
    for d in lista:
        achados = [x for x in r["achados"][d["nome"]] if x["exaltados"] > 0]
        melhor = min(achados, key=lambda x: x["exaltados"]) if achados else None
        itens.append({**d, "atual": melhor["exaltados"] if melhor else None, "achado": melhor["nome"] if melhor else None,
                      "tendencia": melhor["tendencia"] if melhor else None,
                      "pronto": bool(melhor and melhor["exaltados"] <= d["alvo"])})
    return {"liga": r["liga"], "cambio": r["cambio"], "itens": itens}


NOTA_MINIMA = 5  # ganho mínimo (nota do mercado.py) para um anúncio contar como bom
compras.prioridades_de = lambda b: prioridades(b)
INTERVALO_VIGIA = 900  # segundos entre checagens
vigia_estado = {}  # lugar -> {"hora", "achados", "erro"}
acordar_vigia = threading.Event()


vistos = set()  # anúncios que já avisei (some ao reiniciar)


def ler_vigias():
    return ler_lista(VIGIAS)


def tocar_descoberta():
    """Três notas subindo, curtas: o som de 'achei algo'."""
    try:
        import winsound
        for frequencia in (784, 988, 1319):
            winsound.Beep(frequencia, 130)
        time.sleep(0.05)
        winsound.Beep(1568, 260)
    except (ImportError, RuntimeError):
        pass


def checar_vigia(v):
    chave = build_atual() + "|" + v["lugar"]
    try:
        r = mercado.procurar(v["lugar"], teto=v["maximo"])
        bons = [x for x in r["achados"] if x["nota"] >= NOTA_MINIMA]
        novos = [x for x in bons if (chave, x["mensagem"]) not in vistos]
        for x in bons:
            x["novo"] = x in novos
            vistos.add((chave, x["mensagem"]))
        vigia_estado[chave] = {"hora": time.time(), "erro": None, "link": r["link"], "achados": bons}
        if novos and config()["som"]:
            tocar_descoberta()
    except Exception as erro:
        print("Vigia:", v["lugar"], repr(erro))
        vigia_estado[chave] = {"hora": time.time(), "erro": str(erro), "achados": []}


def vigiar():
    """Com o app ligado, confere de tempos em tempos as buscas guardadas (uma por vez, devagar)."""
    while True:
        for v in ler_vigias():
            ultima = vigia_estado.get(build_atual() + "|" + v["lugar"], {}).get("hora", 0)
            if time.time() - ultima >= INTERVALO_VIGIA:
                checar_vigia(v)
        if time.time() - ultimo_pedido < 300:  # só com a janela aberta: refaz "O que comprar" se o personagem mudou
            try:
                compras.atualizar()
            except Exception as erro:
                print("Erro compras:", repr(erro))
        acordar_vigia.wait(60)
        acordar_vigia.clear()


def status_login():
    """Está logado no Claude? (só lê o estado, não mexe em nada)"""
    voz = SourceFileLoader("voz", os.path.join(AQUI, "voz.pyw")).load_module()
    try:
        r = subprocess.run([voz.CLAUDE, "auth", "status"], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=20, creationflags=0x08000000)
        return bool(json.loads(r.stdout).get("loggedIn"))
    except Exception:
        return False


def entrar_na_conta():
    """Abre a janela de login do Claude (o navegador abre sozinho; quem entra é o usuário)."""
    voz = SourceFileLoader("voz", os.path.join(AQUI, "voz.pyw")).load_module()
    subprocess.Popen([voz.CLAUDE, "auth", "login"], creationflags=0x00000010)  # janela própria




def apagar_capturas(arquivo, todas, decisao=None):
    apagados = 0
    nomes = [os.path.basename(c["arquivo"]) for c in ler_capturas(1000)] if todas else [os.path.basename(arquivo or "")]
    for nome in nomes:
        caminho = os.path.join(CAPTURAS, nome)
        if nome and os.path.isfile(caminho) and nome.endswith((".txt", ".png")):
            os.remove(caminho)
            apagados += 1
    return apagados


def texto_estimativa(item_texto):
    """Uma frase com a estimativa de preço do raro, para a IA usar (vazio se não der)."""
    try:
        r = raros.estimar(item_texto)
    except Exception as erro:
        return "\n\n(Não consegui estimar o preço agora: %s)" % erro
    if r.get("aviso") or "mediana" not in r:
        return "\n\nEstimativa de preço pelos anúncios parecidos: %s" % (r.get("aviso") or "nenhuma")
    return ("\n\nEstimativa de preço pelos anúncios parecidos no site de troca (em exalted, os mais baratos de %d achados): "
            "mínimo %s, mediana %s, máximo %s; confiança %s; %d anúncios parecidos no total."
            % (r["amostra"], r["minimo"], r["mediana"], r["maximo"], r["confianca"], r["total"]))


def perguntar_ia(texto, arquivo):
    voz = SourceFileLoader("voz", os.path.join(AQUI, "voz.pyw")).load_module()
    anexo, pergunta = None, texto
    if arquivo:
        anexo = os.path.join(CAPTURAS, os.path.basename(arquivo))
        if anexo.endswith(".txt"):
            with open(anexo, encoding="utf-8") as f:
                conteudo = f.read()
            texto += "\n\nTexto do item:\n" + conteudo + texto_estimativa(conteudo)
            anexo = None
    return memoria.processar(voz.perguntar(texto, anexo, INSTRUCOES), pergunta)


class Pedidos(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def responder(self, corpo, tipo="application/json; charset=utf-8", codigo=200):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def permitido(self):
        global ultimo_pedido
        if self.headers.get("Host") not in (f"127.0.0.1:{PORTA}", f"localhost:{PORTA}"):
            self.responder({"erro": "recusado"}, codigo=403)
            return False
        ultimo_pedido = time.time()
        return True

    def do_GET(self):
        if not self.permitido():
            return
        url = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        try:
            if url.path == "/":
                with open(os.path.join(AQUI, "web", "index.html"), "rb") as f:
                    self.responder(f.read(), "text/html; charset=utf-8")
            elif url.path.startswith("/fundos/") and url.path.endswith(".jpg"):
                with open(os.path.join(AQUI, "web", "fundos", os.path.basename(url.path)), "rb") as f:
                    self.responder(f.read(), "image/jpeg")
            elif url.path == "/api/boneco":
                atualizar()
                b = boneco.coletar(q.get("estagio") or None)
                b["prioridades"] = prioridades(b)
                b["lineage"] = sorted(preco.nomes_lineage())
                imagens.ilustrar(b)
                self.responder(b)
            elif url.path == "/api/setup":
                self.responder(situacao_setup())
            elif url.path == "/api/estado":
                self.responder({"ia": config()["ia"], "som": config()["som"], "navegador": config()["navegador"], "compra_direta": config()["compra_direta"], "captura": captura_ligada(), "capturas": ler_capturas(), "pob_salvo": pob_salvo_em()})
            elif url.path == "/api/desejos":
                self.responder(desejos_com_preco())
            elif url.path == "/api/oportunidades":
                self.responder(oportunidades.relatorio())
            elif url.path == "/api/vigias":
                chave = build_atual() + "|"
                self.responder({"vigias": [{**v, **vigia_estado.get(chave + v["lugar"], {"hora": None, "achados": []}),
                                            "minutos": None if chave + v["lugar"] not in vigia_estado else int((time.time() - vigia_estado[chave + v["lugar"]]["hora"]) / 60)}
                                           for v in ler_vigias()]})
            elif url.path == "/api/preco" and q.get("q"):
                self.responder(preco.consultar([q["q"]]))
            elif url.path == "/api/runas":
                self.responder(runas.sugerir())
            elif url.path == "/api/preco_troca" and q.get("q"):
                try:
                    self.responder(raros.preco_troca(q["q"], q.get("base") or None))
                except RuntimeError as erro:
                    self.responder({"erro": str(erro)})
            elif url.path == "/api/preco_raro":
                nome = os.path.basename(q.get("n", ""))
                with open(os.path.join(CAPTURAS, nome), encoding="utf-8", errors="replace") as f:
                    self.responder(raros.estimar(f.read()))
            elif url.path == "/api/mapas":
                self.responder({**mapas.coletar(CAPTURAS), "waystone": waystone.tela()})
            elif url.path == "/api/atlas":
                resistencias, lista = None, None
                try:  # as dicas continuam mesmo sem personagem escolhido ou sem o log
                    resistencias = boneco.coletar()["resistencias"]
                except Exception as erro:
                    print("Atlas sem personagem:", repr(erro))
                try:
                    lista = mapas.coletar(CAPTURAS).get("mapas")
                except Exception as erro:
                    print("Atlas sem mapas:", repr(erro))
                self.responder(atlas.tela(resistencias, lista))
            elif url.path == "/api/passivas":
                self.responder(passivas.coletar(q.get("estagio") or None))
            elif url.path == "/api/passivas_desenho":
                self.responder(passivas.desenho(q.get("estagio") or None))
            elif url.path == "/api/alvo":
                try:
                    self.responder(alvo.calcular(q.get("estagio") or None))
                except Exception as erro:  # estimativa é um extra: nunca derruba a tela
                    print("Alvo do guia indisponível:", repr(erro))
                    self.responder({"erro": "Não consegui calcular o alvo do guia agora."})
            elif url.path == "/api/comprar":
                compras.atualizar()
                self.responder(compras.ler())
            elif url.path == "/api/orcamento":
                try:
                    valor = float(q.get("valor", "0").replace(",", "."))
                    if valor <= 0:
                        raise ValueError
                except ValueError:
                    self.responder({"erro": "Digite um valor maior que zero."})
                else:
                    try:
                        self.responder(compras.orcamento(valor, "divine" if q.get("moeda") == "divine" else "exalted"))
                    except Exception as erro:
                        print("Orçamento:", repr(erro))
                        self.responder({"erro": str(erro)[:160] or "Não consegui montar agora."})
            elif url.path == "/api/memoria":
                self.responder({"linhas": memoria.listar(), "maximo": memoria.MAXIMO})
            elif url.path == "/api/guardados":
                self.responder({"itens": guardados.listar()})
            elif url.path == "/api/combinacoes":
                try:
                    self.responder(guardados.combinacoes(traduzir_bases))
                except Exception as erro:
                    print("Combinações:", repr(erro))
                    self.responder({"erro": "Não consegui testar as combinações agora."})
            elif url.path == "/api/versao":
                self.responder(atualizador.conferir(bool(q.get("forcar"))))
            elif url.path == "/api/login":
                self.responder({"logado": status_login()})
            elif url.path == "/api/imagem":
                with open(os.path.join(CAPTURAS, os.path.basename(q.get("n", ""))), "rb") as f:
                    self.responder(f.read(), "image/png")
            else:
                self.responder({"erro": "não existe"}, codigo=404)
        except Exception as erro:
            print("Erro:", url.path, repr(erro))
            self.responder({"erro": str(erro)}, codigo=500)

    def do_POST(self):
        # o cabeçalho próprio impede que outro site aberto no navegador mande comandos
        if not self.permitido() or self.headers.get("X-Conselheiro") != "1":
            return
        try:
            dados = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)) or b"{}")
            if self.path == "/api/config":
                novo = {**config(), **{k: bool(v) for k, v in dados.items() if k in ("ia", "som", "compra_direta")}}
                if dados.get("navegador") in ("padrao", "edge", "chrome"):
                    novo["navegador"] = dados["navegador"]
                mudou = novo.get("compra_direta") != config().get("compra_direta")
                with open(CONFIG, "w", encoding="utf-8") as f:
                    json.dump(novo, f)
                if mudou:  # as listas de compra foram feitas com o outro filtro: refaz na próxima visita
                    compras.estado["assinatura"], compras.estado["feito_em"] = "refazer", 0
                self.responder({"ok": True})
            elif self.path == "/api/comprar_refazer":
                compras.atualizar(forcar=True)
                self.responder(compras.ler())
            elif self.path == "/api/atualizar":
                self.responder(atualizador.atualizar())
                threading.Timer(1.5, atualizador.reiniciar).start()
            elif self.path == "/api/link_anuncio":
                self.responder(mercado.link_do_anuncio(str(dados.get("conta", "")), str(dados.get("base", ""))))
            elif self.path == "/api/abrir_link":
                url = str(dados.get("url", ""))
                if not url.startswith("https://"):
                    raise ValueError("Só abro endereços https.")
                abrir_url(url)
                self.responder({"ok": True})
            elif self.path == "/api/abrir_pob":
                abrir_pob()
                self.responder({"ok": True})
            elif self.path == "/api/equipei_comprado":
                self.responder(marcar_comprado(str(dados.get("texto", ""))[:6000], str(dados.get("lugar", ""))))
            elif self.path == "/api/passivas_marcar":
                self.responder({"marcas": passivas.alternar_marca(boneco.coletar()["nome"], dados["no"])})
            elif self.path == "/api/equipei":
                if dados.get("desfazer"):
                    todos = boneco.ler_equipado()
                    todos.pop(boneco.coletar()["nome"], None)
                    boneco.gravar_equipado(todos)
                    self.responder({"ok": True})
                else:
                    self.responder(marcar_equipado(dados.get("captura"), str(dados.get("texto", ""))[:8000], str(dados.get("lugar", ""))))
            elif self.path == "/api/login":
                entrar_na_conta()
                self.responder({"ok": True})
            elif self.path == "/api/guardar":
                texto = dados.get("texto") or ""
                if dados.get("arquivo"):
                    with open(os.path.join(CAPTURAS, os.path.basename(dados["arquivo"])), encoding="utf-8", errors="replace") as f:
                        texto = f.read()
                texto = texto.replace("\r", "")
                if not texto.strip().startswith(("Item Class", "Rarity")) and "Rarity:" not in texto[:200]:
                    self.responder({"aviso": "Só guardo itens copiados do jogo (com o texto)."})
                elif em_portugues(texto):
                    self.responder({"aviso": "Esse item está em português. Copie de novo com o jogo em inglês."})
                else:
                    self.responder(guardados.guardar(texto[:8000]))
            elif self.path == "/api/guardar_remover":
                self.responder(guardados.remover(str(dados.get("id", ""))))
            elif self.path == "/api/apagar":
                self.responder({"apagados": apagar_capturas(dados.get("arquivo"), bool(dados.get("todas")), dados.get("decisao"))})
            elif self.path == "/api/setup":
                escolher_personagem(str(dados.get("arquivo", "")), str(dados.get("guia", "")))
                self.responder({"ok": True})
            elif self.path == "/api/captura":
                arquivo = "ligar.bat" if dados.get("ligar") else "parar.bat"
                subprocess.run(["cmd", "/c", os.path.join(AQUI, arquivo)], creationflags=0x08000000, timeout=20)
                time.sleep(1)
                self.responder({"captura": captura_ligada()})
            elif self.path == "/api/desejos":
                lista = [d for d in ler_desejos() if d["nome"].lower() != str(dados.get("nome", "")).lower()]
                if not dados.get("remover"):
                    lista.append({"nome": str(dados["nome"]).strip()[:80], "alvo": float(dados["alvo"])})
                gravar_desejos(lista)
                self.responder({"ok": True})
            elif self.path == "/api/vigias":
                lista = [v for v in ler_vigias() if v["lugar"] != dados.get("lugar")]
                if dados.get("remover"):
                    vigia_estado.pop(build_atual() + "|" + str(dados.get("lugar")), None)
                else:
                    if dados.get("lugar") not in mercado.CATEGORIAS:
                        raise LookupError("Lugar desconhecido.")
                    lista.append({"lugar": dados["lugar"], "maximo": float(dados["maximo"])})
                    vigia_estado.pop(build_atual() + "|" + dados["lugar"], None)  # força checar já
                gravar_lista(VIGIAS, lista)
                acordar_vigia.set()
                self.responder({"ok": True})
            elif self.path == "/api/mercado":
                self.responder(mercado.procurar(str(dados.get("lugar", ""))))
            elif self.path == "/api/mapas_linha":
                waystone.mudar_nivel(str(dados.get("codigo", "")), int(dados.get("nivel", 0)))
                self.responder({"ok": True})
            elif self.path == "/api/atlas":
                atlas.marcar(str(dados.get("codigo", "")), bool(dados.get("feito")))
                self.responder({"ok": True})
            elif self.path == "/api/estagio":
                escolher_estagio(str(dados.get("estagio", "")))
                self.responder({"ok": True})
            elif self.path == "/api/triar":
                with open(os.path.join(CAPTURAS, os.path.basename(str(dados.get("captura", "")))), encoding="utf-8", errors="replace") as f:
                    texto_item = f.read()
                try:
                    r = triagem.triar(texto_item, lambda t: comparar_item(t, None))
                    try:
                        if r.get("veredito") == "GUARDAR":  # o app lembra: quando cair algo que complete, ele avisa
                            if guardados.guardar(texto_item, auto=True).get("ok"):
                                r["motivo"] += " Guardei na lista de guardados."
                        elif r.get("veredito") != "?" and not r.get("mapa"):
                            c = guardados.com_guardados(texto_item, traduzir_bases)
                            if c and c["nota"] >= 3:
                                r["veredito"] = "USAR JUNTO"
                                extra = (" Fecha 75% de " + ", ".join(c["fecha"]) + ".") if c["fecha"] else ""
                                r["motivo"] = f"Junto com o guardado {c['guardado']} (lugares: {' e '.join(c['lugares'])}) melhora o personagem.{extra} Quando vestir, tire o que está nesses lugares."
                    except Exception as erro:
                        print("Guardados na triagem:", repr(erro))
                    self.responder(r)
                except Exception as erro:
                    self.responder({"titulo": "Item", "veredito": "?", "motivo": "Não consegui avaliar: %s" % erro, "preco": ""})
            elif self.path == "/api/comparar":
                self.responder(comparar_item(str(dados.get("texto", ""))[:8000], dados.get("captura")))
            elif self.path == "/api/memoria_apagar":
                self.responder({"aviso": memoria.apagar(int(dados.get("id", 0)))})
            elif self.path == "/api/memoria_trocar":
                self.responder({"aviso": memoria.trocar(int(dados.get("id", 0)), dados.get("texto", ""))})
            elif self.path == "/api/perguntar":
                if not config()["ia"]:
                    self.responder({"resposta": "A IA está desligada em Ajustes."})
                elif not ia_ocupada.acquire(blocking=False):
                    self.responder({"resposta": "Ainda estou respondendo a pergunta anterior."})
                else:
                    try:
                        texto = str(dados.get("texto", ""))[:2000]
                        resposta, conflito = perguntar_ia(texto, dados.get("captura"))
                        self.responder({"resposta": resposta, "conflito": conflito})
                    finally:
                        ia_ocupada.release()
            else:
                self.responder({"erro": "não existe"}, codigo=404)
        except Exception as erro:
            print("Erro:", self.path, repr(erro))
            self.responder({"erro": str(erro)}, codigo=500)


def exe_do_navegador(nome):
    """Caminho do Edge ou do Chrome neste PC (ou None)."""
    if nome == "edge":
        pastas = [os.path.join(b or "", "Microsoft", "Edge", "Application", "msedge.exe")
                  for b in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"))]
    elif nome == "chrome":
        pastas = [os.path.join(b or "", "Google", "Chrome", "Application", "chrome.exe")
                  for b in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA"))]
    else:
        return None
    return next((c for c in pastas if os.path.exists(c)), None)


def abrir_url(url, como_janela=False):
    """Abre no navegador que o jogador escolheu em Ajustes (padrão: o do Windows)."""
    exe = exe_do_navegador(config().get("navegador", "padrao"))
    if exe:
        subprocess.Popen([exe, f"--app={url}", "--window-size=1180,820"] if como_janela else [exe, url])
    elif como_janela:
        os.startfile(url)
    else:
        webbrowser.open(url)


def abrir_janela():
    abrir_url(ENDERECO, como_janela=True)


def fechar_quando_parado(servidor):
    while time.time() - ultimo_pedido < 600:  # a janela avisa que está aberta a cada 30 s
        time.sleep(30)
    servidor.shutdown()


def main():
    so_servidor = "--servidor" in sys.argv
    ThreadingHTTPServer.allow_reuse_address = False
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Pedidos)
    except OSError:  # já está rodando: só abre a janela
        if not so_servidor:
            abrir_janela()
        return
    if not so_servidor:
        abrir_janela()
        threading.Thread(target=fechar_quando_parado, args=(servidor,), daemon=True).start()
    threading.Thread(target=vigiar, daemon=True).start()
    servidor.serve_forever()


if __name__ == "__main__":
    main()
