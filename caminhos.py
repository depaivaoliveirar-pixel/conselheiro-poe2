"""Onde ficam as coisas neste PC: pasta Documentos, builds do Path of Building e o log do jogo.

Nada aqui é fixo: cada pessoa tem o jogo e o Documentos num lugar. Só leitura.
"""
import ctypes
import glob
import json
import os
import re
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))


def documentos():
    """Pasta Documentos de verdade (segue o OneDrive se o Windows redirecionou)."""
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]
        ident = uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7")
        guid = GUID(ident.time_low, ident.time_mid, ident.time_hi_version, (ctypes.c_ubyte * 8)(*ident.bytes[8:]))
        saida = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(saida)) == 0:
            return saida.value
    except (AttributeError, OSError):
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def pob_builds():
    return os.path.join(documentos(), "Path of Building (PoE2)", "Builds")


def planner():
    return os.path.join(documentos(), "My Games", "Path of Exile 2", "BuildPlanner")


def arquivos_do_pob():
    """Nomes (relativos) dos arquivos de build salvos no Path of Building, mais novos primeiro."""
    pasta = pob_builds()
    achados = glob.glob(os.path.join(pasta, "**", "*.xml"), recursive=True)
    achados.sort(key=os.path.getmtime, reverse=True)
    return [os.path.relpath(a, pasta) for a in achados]


def _bibliotecas_steam():
    pastas = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as chave:
            pastas.append(winreg.QueryValueEx(chave, "SteamPath")[0].replace("/", "\\"))
    except (ImportError, OSError):
        pass
    pastas += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    extras = []
    for p in pastas:
        try:
            with open(os.path.join(p, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
                extras += [m.replace("\\\\", "\\") for m in re.findall(r'"path"\s+"([^"]+)"', f.read())]
        except OSError:
            pass
    return pastas + extras


def log_do_jogo():
    """Caminho do Client.txt do Path of Exile 2, ou None. Aceita um caminho em config.json ("log")."""
    candidatos = []
    try:
        with open(os.path.join(AQUI, "config.json"), encoding="utf-8") as f:
            candidatos.append(json.load(f).get("log") or "")
    except (OSError, ValueError):
        pass
    for pasta in _bibliotecas_steam():
        candidatos.append(os.path.join(pasta, "steamapps", "common", "Path of Exile 2", "logs", "Client.txt"))
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base:
            candidatos.append(os.path.join(base, "Grinding Gear Games", "Path of Exile 2", "logs", "Client.txt"))
    return next((c for c in candidatos if c and os.path.exists(c)), None)
