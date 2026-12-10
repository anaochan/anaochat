"""Falha se o pacote ou os LoRAs tiverem rastros da máquina de quem gerou (usuário do Windows, pasta pessoal).

uso: python build/checar_rastros.py <pasta ou arquivo> [...]
"""
import getpass
import os
import sys
from pathlib import Path


def termos() -> list[bytes]:
    t = {getpass.getuser(), os.environ.get("USERNAME", ""), Path.home().name, str(Path.home())}
    out = []
    for s in t:
        if len(s) >= 3:
            out += [s.encode(), s.encode("utf-16-le"), s.replace("\\", "/").encode()]
    return [x.lower() for x in out]


def main(alvos):
    ts = termos()
    sujos = []
    for alvo in map(Path, alvos):
        arquivos = [alvo] if alvo.is_file() else [p for p in alvo.rglob("*") if p.is_file()]
        for f in arquivos:
            dados = f.read_bytes().lower()
            if any(t in dados for t in ts):
                sujos.append(f)
    if sujos:
        print("RASTROS PESSOAIS encontrados em:")
        for f in sujos:
            print("  ", f)
        sys.exit(1)
    print(f"ok: nenhum rastro pessoal em {', '.join(alvos)}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["dist/anaochat"])
