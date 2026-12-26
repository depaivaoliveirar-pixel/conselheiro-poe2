"""Companion de voz: segure F10 no PoE2, pergunte, solte. A resposta é falada.

A cada aperto de F10: grava o microfone enquanto a tecla estiver segurada, tira UM print
do jogo, transcreve no próprio PC e manda texto + print para o Claude responder.
Não aperta tecla nem clica no jogo. Roda com o Python de whisper-tools (ver ligar.bat).

Sair: Ctrl+Alt+F9 ou parar.bat.  Teste sem microfone: python voz.pyw --teste "pergunta"
"""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import wave
import winsound
from importlib.machinery import SourceFileLoader

AQUI = os.path.dirname(os.path.abspath(__file__))
if sys.stderr is None:  # pythonw não tem janela: erros vão para voz.log
    sys.stdout = sys.stderr = open(os.path.join(AQUI, "voz.log"), "a", encoding="utf-8", buffering=1)

sys.path.insert(0, AQUI)
import memoria  # noqa: E402

captura = SourceFileLoader("captura", os.path.join(AQUI, "captura.pyw")).load_module()

CLAUDE = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
WAV = os.path.join(tempfile.gettempdir(), "poe2-voz.wav")
CONVERSAS = os.path.join(AQUI, "conversas.md")
SEM_JANELA = 0x08000000
VK_F9, VK_F10, VK_CONTROL, VK_ALT = 0x78, 0x79, 0x11, 0x12
VOCABULARIO = ("Path of Exile 2. Espectro, lacaios, cetro, amuleto, anel, orbe divino, exaltado, caos, "
               "runa, gema, resistência a fogo, gelo e raio, espírito, escudo de energia, Demon Magus.")
INSTRUCOES = ("Sua resposta será LIDA EM VOZ ALTA durante o jogo: português falado, no máximo 3 frases curtas, "
              "sem markdown, listas, emojis nem caminhos de arquivo. Comece pelo veredito. A pergunta veio de "
              "transcrição de voz e pode ter palavras trocadas: interprete pelo contexto do jogo.")
PERMITIDO = ["Read", "Glob", "Grep", "WebSearch", "Bash(py estado.py)", "Bash(py boneco.py)", "Bash(py preco.py:*)"]

sessao = {"id": None, "quando": 0}
fala = None


def falar(texto):
    global fala
    calar()
    comando = ("[Console]::InputEncoding = [Text.Encoding]::UTF8; Add-Type -AssemblyName System.Speech; "
               "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
               "try { $s.SelectVoice('Microsoft Maria Desktop') } catch {}; $s.Rate = 2; "
               "$s.Speak([Console]::In.ReadToEnd())")
    fala = subprocess.Popen(["powershell", "-NoProfile", "-Command", comando], stdin=subprocess.PIPE,
                            creationflags=SEM_JANELA)
    fala.stdin.write(texto.encode("utf-8"))
    fala.stdin.close()


def calar():
    if fala and fala.poll() is None:
        fala.kill()


def perguntar(pergunta, imagem, instrucoes=INSTRUCOES):
    if time.time() - sessao["quando"] > 1800:  # conversa parada há 30 min: começa outra
        sessao["id"] = None
    texto = pergunta
    if imagem:
        texto += (f"\n\n(Print do jogo tirado agora: {imagem} — abra com Read. Se houver um item com a descrição "
                  "aberta, é dele que estou falando.)")
    comando = [CLAUDE, "-p", "--output-format", "json", "--model", "sonnet", "--strict-mcp-config",
               "--setting-sources", "project,local", "--permission-mode", "default",
               "--append-system-prompt", instrucoes + memoria.instrucoes(), "--allowedTools", *PERMITIDO]
    if sessao["id"]:
        comando += ["--resume", sessao["id"]]
    r = subprocess.run(comando, input=texto, capture_output=True, encoding="utf-8", errors="replace",
                       cwd=AQUI, timeout=180, creationflags=SEM_JANELA)
    try:
        saida = json.loads(r.stdout)
    except ValueError:
        print("Claude falhou:", r.returncode, r.stdout[-500:], r.stderr[-500:])
        return "Não consegui falar com o Claude. Veja o arquivo voz ponto log."
    resposta = saida.get("result") or "Fiquei sem resposta."
    if saida.get("is_error"):
        print("Claude respondeu com erro:", resposta)
        if "login" in resposta.lower() or "logged in" in resposta.lower():
            return "Falta entrar na conta do Claude. No app, vá em Ajustes e clique em Entrar na conta."
        return "O Claude deu um erro. Veja o arquivo voz ponto log."
    sessao.update(id=saida.get("session_id"), quando=time.time())
    return resposta


def responder(modelo, imagem):
    try:
        import numpy as np
        with wave.open(WAV, "rb") as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        trechos, _ = modelo.transcribe(audio, language="pt", vad_filter=True, initial_prompt=VOCABULARIO)
        pergunta = " ".join(t.text.strip() for t in trechos).strip()
        if not pergunta:
            falar("Não ouvi nada. Confira o microfone.")
            return
        resposta, conflito = memoria.processar(perguntar(pergunta, imagem), pergunta)
        if conflito and "?" not in resposta:
            resposta += f" Está anotado: {conflito['antiga']}. Troco?"
        with open(CONVERSAS, "a", encoding="utf-8") as f:
            f.write(f"**{time.strftime('%d/%m %H:%M')} — você:** {pergunta}\n\n**Claude:** {resposta}\n\n")
        falar(resposta)
    except Exception as erro:
        print("Erro:", repr(erro))
        falar("Deu erro. Veja o arquivo voz ponto log.")
    finally:
        try:
            os.remove(WAV)
        except OSError:
            pass


def mci(comando):
    erro = ctypes.windll.winmm.mciSendStringW(comando, None, 0, None)
    if erro:
        raise OSError(f"gravação falhou ({erro}): {comando}")


def gravar_enquanto_segura():
    """Grava o microfone padrão até soltar F10 (máximo 30 s). Devolve os segundos gravados."""
    mci("open new type waveaudio alias mic")
    try:
        mci("set mic bitspersample 16 channels 1 samplespersec 16000 alignment 2 bytespersec 32000")
        mci("record mic")
        inicio = time.time()
        while captura.apertada(VK_F10) and time.time() - inicio < 30:
            time.sleep(0.03)
        duracao = time.time() - inicio
        mci("stop mic")
        mci(f'save mic "{WAV}"')
        return duracao
    finally:
        mci("close mic")


def carregar_modelo():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8", local_files_only=True)


def main():
    captura.CreateMutexW(None, False, "poe2-conselheiro-voz")
    if ctypes.get_last_error() == 183:  # já está rodando
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except OSError:
        pass
    modelo = carregar_modelo()
    winsound.Beep(1500, 120)
    trabalho = None
    while True:
        time.sleep(0.03)
        if captura.apertada(VK_F9) and captura.apertada(VK_CONTROL) and captura.apertada(VK_ALT):
            calar()
            return
        if not captura.apertada(VK_F10):
            continue
        calar()  # apertar de novo interrompe a fala
        if captura.jogo_na_frente() and not (trabalho and trabalho.is_alive()):
            try:
                janela = captura.GetForegroundWindow()
                winsound.Beep(1000, 70)
                imagem = captura.salvar_print(janela)
                duracao = gravar_enquanto_segura()
                winsound.Beep(700, 70)
                if duracao >= 0.6:  # toque curto só serve para calar
                    trabalho = threading.Thread(target=responder, args=(modelo, imagem), daemon=True)
                    trabalho.start()
            except OSError as erro:
                print("Erro:", erro)
                falar("Não consegui gravar. Confira o microfone.")
        while captura.apertada(VK_F10):
            time.sleep(0.03)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--teste":
        sys.stdout.reconfigure(encoding="utf-8")
        print(memoria.processar(perguntar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None), sys.argv[2])[0])
    else:
        main()
