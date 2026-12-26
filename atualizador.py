"""Atualização do programa pelo GitHub (só do repositório fixo abaixo).

Confere a última versão publicada, baixa o zip de atualização, confere a assinatura (SHA-256) quando o GitHub informa,
troca os arquivos do programa e NUNCA toca nas listas e dados do jogador (personagem, desejos, vigias, histórico,
capturas, config, cache). Depois reinicia o app.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = "depaivaoliveirar-pixel/conselheiro-poe2"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
CABECALHOS = {"User-Agent": "conselheiro-poe2-atualizador", "Accept": "application/vnd.github+json"}
ENDERECOS_OK = ("https://github.com/" + REPO + "/", "https://api.github.com/repos/" + REPO + "/")
PROTEGIDOS = {"personagens.json", "desejos.json", "vigias.json", "config.json", "historico.json", "equipado.json", "memoria.json", "app.log", "voz.log"}
PASTAS_PROTEGIDAS = ("capturas/", "cache/", "builds/", "copias-pob/", "pacote/", "conversas/")
EXTENSOES = (".py", ".pyw", ".bat", ".html", ".lua", ".md", ".txt", ".js", ".css")
_cache = {"quando": 0, "dados": None}


def versao_atual():
    try:
        with open(os.path.join(AQUI, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "0"


def _numeros(v):
    return [int(x) for x in re.findall(r"\d+", v)]


def _pedir(url, limite=60 * 1024 * 1024):
    if not url.startswith(ENDERECOS_OK):
        raise ValueError("Endereço de atualização não permitido.")
    pedido = urllib.request.Request(url, headers=CABECALHOS)
    with urllib.request.urlopen(pedido, timeout=60) as r:
        dados = r.read(limite + 1)
    if len(dados) > limite:
        raise ValueError("Arquivo grande demais.")
    return dados


def conferir(forcar=False):
    """{"atual", "nova", "tem_nova", "notas", "zip", "sha256"} ou {"atual", "erro"} (sem internet não atrapalha)."""
    if not forcar and _cache["dados"] and time.time() - _cache["quando"] < 3600:
        return _cache["dados"]
    atual = versao_atual()
    try:
        rel = json.loads(_pedir(API))
        nova = rel["tag_name"].lstrip("v")
        ativo = next((a for a in rel.get("assets", []) if re.fullmatch(r"conselheiro-poe2-atualizacao-[\d.\-]+\.zip", a["name"])), None)
        dados = {"atual": atual, "nova": nova, "tem_nova": _numeros(nova) > _numeros(atual) and bool(ativo),
                 "notas": (rel.get("body") or "")[:600], "zip": ativo["browser_download_url"] if ativo else "",
                 "sha256": (ativo.get("digest") or "").removeprefix("sha256:") if ativo else ""}
    except Exception as erro:
        dados = {"atual": atual, "erro": str(erro)[:120]}
    _cache.update(quando=time.time(), dados=dados)
    return dados


def aplicar_zip(caminho_zip, destino):
    """Troca os arquivos do programa em `destino` pelos do zip. Devolve a lista do que mudou."""
    mudou = []
    with zipfile.ZipFile(caminho_zip) as z:
        for info in z.infolist():
            nome = info.filename
            if info.is_dir() or not nome.startswith("conselheiro-poe2/"):
                continue
            rel = nome[len("conselheiro-poe2/"):]
            partes = rel.split("/")
            if not rel or ".." in partes or rel.startswith("/") or ":" in rel:
                raise ValueError("Caminho suspeito no zip: " + nome)
            if rel in PROTEGIDOS or rel.startswith(PASTAS_PROTEGIDAS) or not rel.endswith(EXTENSOES):
                continue
            alvo = os.path.join(destino, *partes)
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with z.open(info) as origem, open(alvo, "wb") as saida:
                shutil.copyfileobj(origem, saida)
            mudou.append(rel)
    return mudou


def atualizar():
    """Baixa, confere e aplica a última versão. Devolve {"ok", "versao"} ou levanta erro com mensagem simples."""
    info = conferir(forcar=True)
    if info.get("erro") or not info.get("tem_nova"):
        raise RuntimeError(info.get("erro") or "Você já está na versão mais nova.")
    dados = _pedir(info["zip"])
    if info.get("sha256") and hashlib.sha256(dados).hexdigest() != info["sha256"]:
        raise RuntimeError("O arquivo baixado não bate com a assinatura do GitHub. Não atualizei.")
    with tempfile.TemporaryDirectory() as pasta:
        z = os.path.join(pasta, "atualizacao.zip")
        with open(z, "wb") as f:
            f.write(dados)
        aplicar_zip(z, AQUI)
    with open(os.path.join(AQUI, "version.txt"), "w", encoding="utf-8") as f:
        f.write(info["nova"] + "\n")
    _cache["dados"] = None
    return {"ok": True, "versao": info["nova"]}


def reiniciar():
    """Abre o app de novo daqui a 3 s (a porta precisa estar livre) e encerra este processo."""
    pyw = os.path.join(AQUI, "app.pyw")
    subprocess.Popen(f'cmd /c "timeout /t 3 /nobreak >nul & start "" pyw "{pyw}""', shell=True,
                     creationflags=0x08000000, cwd=AQUI)
    os._exit(0)
