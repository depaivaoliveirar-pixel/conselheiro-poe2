"""Salva em capturas/ o item que VOCÊ copiou no PoE2 (Ctrl+C) e prints (F9).
F8 em cima de um item: copia e mostra o veredito por cima do jogo.

Regras seguidas (API/termos da GGG): não lê memória nem arquivos do jogo, não
clica, e lê a área de transferência/tela uma única vez por tecla apertada
manualmente. A única tecla mandada ao jogo é um Ctrl+C por aperto de F8 (uma
tecla sua, uma ação); nunca sozinho, por tempo ou pela tela.
Teclas simuladas por outros programas são ignoradas.

Sair: Ctrl+Alt+F9, ou dê dois cliques em parar.bat.
"""
import ctypes
import os
import struct
import subprocess
import sys
import threading
import time
import winsound
import zlib
from ctypes import wintypes as w

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "capturas")
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, w.WPARAM, w.LPARAM)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", w.DWORD), ("scanCode", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


def _api(dll, nome, res, *args):
    f = getattr(dll, nome)
    f.restype, f.argtypes = res, args
    return f


SetWindowsHookExW = _api(user32, "SetWindowsHookExW", w.HHOOK, ctypes.c_int, HOOKPROC, w.HINSTANCE, w.DWORD)
CallNextHookEx = _api(user32, "CallNextHookEx", LRESULT, w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM)
GetMessageW = _api(user32, "GetMessageW", w.BOOL, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
PostQuitMessage = _api(user32, "PostQuitMessage", None, ctypes.c_int)
GetAsyncKeyState = _api(user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
GetForegroundWindow = _api(user32, "GetForegroundWindow", w.HWND)
GetWindowThreadProcessId = _api(user32, "GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD))
GetClientRect = _api(user32, "GetClientRect", w.BOOL, w.HWND, ctypes.POINTER(w.RECT))
ClientToScreen = _api(user32, "ClientToScreen", w.BOOL, w.HWND, ctypes.POINTER(w.POINT))
GetClipboardSequenceNumber = _api(user32, "GetClipboardSequenceNumber", w.DWORD)
OpenClipboard = _api(user32, "OpenClipboard", w.BOOL, w.HWND)
CloseClipboard = _api(user32, "CloseClipboard", w.BOOL)
GetClipboardData = _api(user32, "GetClipboardData", w.HANDLE, w.UINT)
GetDC = _api(user32, "GetDC", w.HDC, w.HWND)
ReleaseDC = _api(user32, "ReleaseDC", ctypes.c_int, w.HWND, w.HDC)
CreateCompatibleDC = _api(gdi32, "CreateCompatibleDC", w.HDC, w.HDC)
CreateCompatibleBitmap = _api(gdi32, "CreateCompatibleBitmap", w.HBITMAP, w.HDC, ctypes.c_int, ctypes.c_int)
SelectObject = _api(gdi32, "SelectObject", w.HGDIOBJ, w.HDC, w.HGDIOBJ)
BitBlt = _api(gdi32, "BitBlt", w.BOOL, w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
              w.HDC, ctypes.c_int, ctypes.c_int, w.DWORD)
GetDIBits = _api(gdi32, "GetDIBits", ctypes.c_int, w.HDC, w.HBITMAP, w.UINT, w.UINT,
                 ctypes.c_void_p, ctypes.c_void_p, w.UINT)
DeleteObject = _api(gdi32, "DeleteObject", w.BOOL, w.HGDIOBJ)
DeleteDC = _api(gdi32, "DeleteDC", w.BOOL, w.HDC)
GlobalLock = _api(kernel32, "GlobalLock", ctypes.c_void_p, w.HGLOBAL)
GlobalUnlock = _api(kernel32, "GlobalUnlock", w.BOOL, w.HGLOBAL)
OpenProcess = _api(kernel32, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
CloseHandle = _api(kernel32, "CloseHandle", w.BOOL, w.HANDLE)
QueryFullProcessImageNameW = _api(kernel32, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD,
                                  w.LPWSTR, ctypes.POINTER(w.DWORD))
CreateMutexW = _api(kernel32, "CreateMutexW", w.HANDLE, ctypes.c_void_p, w.BOOL, w.LPCWSTR)
GetModuleHandleW = _api(kernel32, "GetModuleHandleW", w.HMODULE, w.LPCWSTR)

VK_SHIFT, VK_CONTROL, VK_ALT, VK_C, VK_F9 = 0x10, 0x11, 0x12, 0x43, 0x78
VK_F8 = 0x77
segurando = set()
MapVirtualKeyW = _api(user32, "MapVirtualKeyW", w.UINT, w.UINT, w.UINT)
keybd_event = _api(user32, "keybd_event", None, w.BYTE, w.BYTE, w.DWORD, ctypes.c_size_t)
janelinha = None  # veredito na tela


def apertada(vk):
    return GetAsyncKeyState(vk) & 0x8000 != 0


def jogo_na_frente():
    pid = w.DWORD()
    GetWindowThreadProcessId(GetForegroundWindow(), ctypes.byref(pid))
    h = OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    nome, n = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
    ok = QueryFullProcessImageNameW(h, 0, nome, ctypes.byref(n))
    CloseHandle(h)
    return bool(ok) and os.path.basename(nome.value).lower().startswith("pathofexile")


def destino(extensao):
    os.makedirs(PASTA, exist_ok=True)
    agora = time.time()
    carimbo = time.strftime("%Y-%m-%d_%H-%M-%S", time.localtime(agora))
    return os.path.join(PASTA, f"{carimbo}-{int(agora % 1 * 1000):03d}.{extensao}")


def ler_texto():
    for _ in range(10):
        if OpenClipboard(None):
            break
        time.sleep(0.03)  # outro programa está com a área de transferência
    else:
        return None
    try:
        h = GetClipboardData(13)  # CF_UNICODETEXT
        if not h:
            return None
        p = GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            GlobalUnlock(h)
    finally:
        CloseClipboard()


def salvar_item(sequencia_antes):
    for _ in range(20):  # espera o jogo escrever (até 1 s)
        time.sleep(0.05)
        if GetClipboardSequenceNumber() != sequencia_antes:
            break
    else:
        return None  # o Ctrl+C não copiou nada: não lê a área de transferência
    texto = ler_texto()
    if not texto or "--------" not in texto:  # todo item do jogo tem separadores
        return None
    caminho = destino("txt")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto.replace("\r\n", "\n"))
    winsound.Beep(1200, 90)
    return caminho


def veredito_na_tela():
    """Um aperto de F8 = um Ctrl+C no jogo, e a janelinha com o veredito do que foi copiado."""
    global janelinha
    antes = GetClipboardSequenceNumber()
    for vk, solta in ((VK_CONTROL, 0), (VK_C, 0), (VK_C, 2), (VK_CONTROL, 2)):
        keybd_event(vk, MapVirtualKeyW(vk, 0), solta, 0)
        time.sleep(0.02)
    caminho = salvar_item(antes)
    if janelinha and janelinha.poll() is None:
        janelinha.kill()  # só uma janelinha por vez
    janelinha = subprocess.Popen([sys.executable, os.path.join(AQUI, "veredito.py"),
                                  os.path.basename(caminho) if caminho else ""])


def salvar_print(janela):
    r, origem = w.RECT(), w.POINT(0, 0)
    GetClientRect(janela, ctypes.byref(r))
    ClientToScreen(janela, ctypes.byref(origem))
    largura, altura = r.right, r.bottom
    if largura <= 0 or altura <= 0:
        return
    tela = GetDC(None)
    mem = CreateCompatibleDC(tela)
    bmp = CreateCompatibleBitmap(tela, largura, altura)
    antigo = SelectObject(mem, bmp)
    BitBlt(mem, 0, 0, largura, altura, tela, origem.x, origem.y, 0x00CC0020)
    SelectObject(mem, antigo)
    # BITMAPINFOHEADER 32 bits, de cima para baixo
    info = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, largura, -altura, 1, 32, 0, 0, 0, 0, 0, 0))
    bgra = ctypes.create_string_buffer(largura * altura * 4)
    linhas = GetDIBits(mem, bmp, 0, altura, bgra, info, 0)
    DeleteObject(bmp)
    DeleteDC(mem)
    ReleaseDC(None, tela)
    if linhas != altura:
        return
    dados = bgra.raw
    rgb = bytearray(largura * altura * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = dados[2::4], dados[1::4], dados[0::4]
    passo = largura * 3
    cru = b"".join(b"\0" + rgb[y * passo:(y + 1) * passo] for y in range(altura))

    def bloco(tipo, corpo):
        return struct.pack(">I", len(corpo)) + tipo + corpo + struct.pack(">I", zlib.crc32(tipo + corpo))

    caminho = destino("png")
    with open(caminho, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
                + bloco(b"IDAT", zlib.compress(cru, 3)) + bloco(b"IEND", b""))
    winsound.Beep(800, 120)
    return caminho


def em_segundo_plano(funcao, *args):
    threading.Thread(target=funcao, args=args, daemon=True).start()


@HOOKPROC
def gancho(codigo, wparam, lparam):
    if codigo == 0:
        k = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
        if k.vkCode in (VK_C, VK_F8, VK_F9) and not k.flags & 0x10:  # 0x10 = tecla simulada
            if wparam in (0x0101, 0x0105):  # soltou
                segurando.discard(k.vkCode)
            elif k.vkCode not in segurando:  # ignora repetição de tecla segurada
                segurando.add(k.vkCode)
                if k.vkCode == VK_F9 and apertada(VK_CONTROL) and apertada(VK_ALT):
                    PostQuitMessage(0)
                elif k.vkCode == VK_C and apertada(VK_CONTROL) and not apertada(VK_SHIFT):
                    if jogo_na_frente():
                        em_segundo_plano(salvar_item, GetClipboardSequenceNumber())
                elif k.vkCode == VK_F8 and not any(map(apertada, (VK_CONTROL, VK_ALT, VK_SHIFT))):
                    if jogo_na_frente():
                        em_segundo_plano(veredito_na_tela)
                elif k.vkCode == VK_F9 and jogo_na_frente():
                    em_segundo_plano(salvar_print, GetForegroundWindow())
    return CallNextHookEx(None, codigo, wparam, lparam)  # o jogo recebe a tecla normalmente


def main():
    mutex = CreateMutexW(None, False, "poe2-conselheiro-captura")
    if ctypes.get_last_error() == 183:  # já está rodando
        winsound.Beep(500, 200)
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # print no tamanho real
    except OSError:
        pass
    if not SetWindowsHookExW(13, gancho, GetModuleHandleW(None), 0):
        raise ctypes.WinError(ctypes.get_last_error())
    winsound.Beep(900, 100)
    winsound.Beep(1300, 100)
    msg = w.MSG()
    while GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        pass
    winsound.Beep(600, 150)
    CloseHandle(mutex)


if __name__ == "__main__":
    main()
