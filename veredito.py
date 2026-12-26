"""Janelinha por cima do jogo com o veredito de um item copiado (a tecla F8 da captura chama este arquivo).

Uso: pyw veredito.py <arquivo em capturas/>     (sem arquivo: avisa que nada foi copiado)
Não recebe foco nem cliques: o mouse e o teclado continuam no jogo. Some sozinha.
O jogo precisa estar em "Windowed Fullscreen" para a janelinha aparecer por cima.
"""
import ctypes
import json
import os
import sys
import threading
import tkinter as tk
import urllib.request
from ctypes import wintypes as w

ENDERECO = "http://127.0.0.1:8765/api/triar"
SEGUNDOS = 12
CORES = {"FICAR": "#6fcf7a", "USAR JUNTO": "#6fcf7a", "GUARDAR": "#7fb4ff", "VENDER NO MERCADO": "#e8c26a",
         "VENDER NO NPC": "#c9c2b4", "DESTRUIR": "#e0684b",
         "MAPA BOM": "#6fcf7a", "MAPA COM CUIDADO": "#e8c26a", "EVITE ESTE MAPA": "#e0684b"}


def avaliar(arquivo):
    pedido = urllib.request.Request(ENDERECO, data=json.dumps({"captura": arquivo}).encode("utf-8"),
                                    headers={"X-Conselheiro": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=90) as r:
            return json.load(r)
    except (OSError, ValueError):
        return {"titulo": "Conselheiro", "veredito": "?", "motivo": "Abra o app do Conselheiro e tente de novo."}


def sem_foco(janela):
    """Marca a janela para nunca pegar o foco e deixar o clique passar para o jogo."""
    user32 = ctypes.WinDLL("user32")
    user32.GetParent.restype, user32.GetParent.argtypes = w.HWND, [w.HWND]
    user32.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
    user32.SetWindowLongW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_long]
    alvo = user32.GetParent(janela.winfo_id()) or janela.winfo_id()
    #          NOACTIVATE   TRANSPARENT  TOOLWINDOW  LAYERED
    extra = 0x08000000 | 0x00000020 | 0x00000080 | 0x00080000
    user32.SetWindowLongW(alvo, -20, user32.GetWindowLongW(alvo, -20) | extra)


def main():
    arquivo = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (OSError, AttributeError):
        pass
    user32 = ctypes.WinDLL("user32")
    user32.GetForegroundWindow.restype = w.HWND
    user32.SetForegroundWindow.argtypes = [w.HWND]
    anterior = user32.GetForegroundWindow()  # o jogo: o Tk toma o foco ao abrir, e ele e devolvido logo abaixo
    janela = tk.Tk()
    janela.overrideredirect(True)
    janela.geometry("+-3000+-3000")  # nasce fora da tela, ate estar marcada como sem foco
    janela.configure(bg="#c5a059")
    caixa = tk.Frame(janela, bg="#14110e", padx=22, pady=12)
    caixa.pack(padx=2, pady=2)
    linha = dict(bg="#14110e", wraplength=520, justify="center")
    veredito = tk.Label(caixa, font=("Segoe UI", 18, "bold"), fg="#c5a059", **linha)
    titulo = tk.Label(caixa, font=("Segoe UI", 11), fg="#ffffff", **linha)
    motivo = tk.Label(caixa, font=("Segoe UI", 10), fg="#c9c2b4", **linha)
    for rotulo in (veredito, titulo, motivo):
        rotulo.pack()

    def pintar(r):
        v = r.get("veredito", "?")
        veredito.config(text=v if v != "?" else "SEM VEREDITO", fg=CORES.get(v, "#c5a059"))
        titulo.config(text=r.get("titulo", ""))
        preco = r.get("preco")
        texto = r.get("motivo", "")
        if preco and preco.split()[0] not in texto:
            texto += f"\nPreço: {preco}"
        if r.get("uso"):
            texto += f"\nServe para: {r['uso']}"
        motivo.config(text=texto)
        janela.update_idletasks()
        janela.geometry(f"+{(janela.winfo_screenwidth() - janela.winfo_reqwidth()) // 2}+60")

    resposta = []
    if arquivo:
        pintar({"veredito": "Avaliando…"})
        threading.Thread(target=lambda: resposta.append(avaliar(arquivo)), daemon=True).start()
    else:
        pintar({"titulo": "Nada foi copiado", "motivo": "Deixe o mouse em cima do item e aperte F8."})

    def esperar():
        if resposta:
            pintar(resposta[0])
            janela.after(SEGUNDOS * 1000, janela.destroy)
        else:
            janela.after(150, esperar)

    janela.update_idletasks()
    sem_foco(janela)
    janela.attributes("-alpha", 0.96)  # sem isto a janela "layered" fica invisivel
    janela.attributes("-topmost", True)
    if arquivo:
        esperar()
    else:
        janela.after(4000, janela.destroy)
    janela.update()
    if anterior:
        user32.SetForegroundWindow(anterior)
    janela.mainloop()


if __name__ == "__main__":
    main()
