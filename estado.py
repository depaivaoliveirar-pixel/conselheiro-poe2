"""Mostra o personagem atual, a build dele e as últimas capturas."""
import glob
import json
import os
import re
import sys
import time

import caminhos
from atualizar_build import atualizar

sys.stdout.reconfigure(encoding="utf-8")
AQUI = os.path.dirname(os.path.abspath(__file__))
LOG = caminhos.log_do_jogo()

builds = atualizar()  # pega arquivos .build novos ou alterados
with open(os.path.join(AQUI, "personagens.json"), encoding="utf-8") as f:
    dados = json.load(f)
atual = dados["atual"]
build = dados["personagens"].get(atual)

# último "subiu de nível" de cada nome (inclui colegas de grupo)
padrao = re.compile(r"\] : (\S+) \(([^)]+)\) (?:chegou ao nível|is now level) (\d+)")
niveis = {}
if LOG:
    with open(LOG, encoding="utf-8", errors="replace") as f:
        for linha in f:
            m = padrao.search(linha)
            if m:
                niveis[m[1]] = (linha[:16], m[2], m[3])

if atual in niveis:
    quando, classe, nivel = niveis[atual]
    print(f"Personagem atual: {atual} ({classe}), nível {nivel} — desde {quando}")
else:
    print(f"Personagem atual: {atual}, nível não encontrado no log (perguntar)")
if build in builds:
    print("Build dele:", os.path.join(AQUI, "builds", build + ".md"))
else:
    print("Build dele: NÃO DEFINIDA (perguntar qual)")
print("Builds disponíveis:", ", ".join(builds) or "nenhuma")

desde = niveis.get(atual, ("",))[0]
outros = [f"{n} ({c}, nível {v})" for n, (q, c, v) in niveis.items() if n != atual and q > desde]
if outros:
    print("Subiram de nível depois do atual (boneco novo dele, ou colega de grupo):", "; ".join(outros[-5:]))

capturas = sorted(glob.glob(os.path.join(AQUI, "capturas", "*.*")), reverse=True)[:5]
print("Capturas (mais nova primeiro):" if capturas else "Nenhuma captura ainda.")
for c in capturas:
    print(f"  há {int((time.time() - os.path.getmtime(c)) / 60)} min  {c}")
