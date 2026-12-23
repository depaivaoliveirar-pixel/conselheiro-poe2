"""Compara um item usando o motor do Path of Building, sem abrir o programa. Não grava nada dele.

comparar(build.xml, texto do item) roda este arquivo em um processo separado, para uma falha
do motor não derrubar o app.
"""
import ctypes as C
import json
import os
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
POB = os.path.join(os.environ.get("APPDATA", ""), "Path of Building Community (PoE2)")


def comparar(build, texto, limite=90):
    if not os.path.exists(os.path.join(POB, "lua51.dll")):
        raise LookupError("Não achei o Path of Building (PoE2) neste PC.")
    r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), build], input=texto.encode("utf-8"),
                       capture_output=True, timeout=limite, creationflags=0x08000000)
    if r.returncode:
        print("Motor do PoB:", r.stderr.decode("utf-8", "replace")[-1500:])
        raise RuntimeError("O Path of Building não conseguiu calcular (ele atualizou?).")
    return json.loads(r.stdout)


def comparar_varios(build, textos):
    """Lista de resultados, um por texto (um item que falhar vira {"erro": ...})."""
    r = comparar(build, "\n@@ITEM@@\n".join(textos), limite=300)
    return r["varios"]



def combinar(build, textos, so_o_primeiro=False):
    """Veste cada par de itens ao mesmo tempo: {"antes": ..., "pares": [{a, b, lugares, depois | erro}]}."""
    return comparar(build, ("@@PARES1@@" if so_o_primeiro else "@@PARES@@") + "\n@@ITEM@@\n".join(textos), limite=300)


def _rodar(build, texto, usuario):
    os.add_dll_directory(POB)
    lib = C.CDLL(os.path.join(POB, "lua51.dll"))

    def fn(nome, resultado, *args):
        f = getattr(lib, nome)
        f.restype, f.argtypes = resultado, list(args)
        return f

    ponteiro = C.c_void_p
    novo, libs = fn("luaL_newstate", ponteiro), fn("luaL_openlibs", None, ponteiro)
    carregar = fn("luaL_loadfile", C.c_int, ponteiro, C.c_char_p)
    empilhar = fn("lua_pushstring", None, ponteiro, C.c_char_p)
    chamar = fn("lua_pcall", C.c_int, ponteiro, C.c_int, C.c_int, C.c_int)
    ler = fn("lua_tolstring", C.c_char_p, ponteiro, C.c_int, ponteiro)
    os.chdir(POB)
    estado = novo()
    libs(estado)

    def conferir(codigo):
        if codigo:
            raise RuntimeError(ler(estado, -1, None).decode("utf-8", "replace"))

    conferir(carregar(estado, os.path.join(AQUI, "motor.lua").encode("mbcs")))
    for a in (POB.replace("\\", "/"), usuario.replace("\\", "/") + "/", build.replace("\\", "/")):
        empilhar(estado, a.encode("mbcs"))
    empilhar(estado, texto)
    conferir(chamar(estado, 4, 1, 0))
    return ler(estado, -1, None)


if __name__ == "__main__":
    usuario = tempfile.mkdtemp()  # pasta descartável no lugar das configurações do PoB
    codigo = 0
    try:
        sys.stdout.buffer.write(_rodar(sys.argv[1], sys.stdin.buffer.read(), usuario))
    except Exception as erro:
        sys.stderr.write(repr(erro))
        codigo = 1
    sys.stdout.flush()
    sys.stderr.flush()
    shutil.rmtree(usuario, ignore_errors=True)
    os._exit(codigo)  # o motor não fecha sozinho de forma limpa

