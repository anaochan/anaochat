# PyInstaller: gera dist/anaochat/anaochat.exe (pasta única, sem console)
from pathlib import Path

ROOT = Path(SPECPATH).parent

a = Analysis(
    [str(ROOT / "build" / "entrada.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "anaochat" / "web"), "anaochat/web"),
           (str(ROOT / "anaochat" / "catalog.json"), "anaochat"),
           (str(ROOT / "anaochat" / "feeds.json"), "anaochat")],
    hiddenimports=["webview", "webview.platforms.edgechromium", "clr_loader", "pythonnet"],
    excludes=["tkinter", "numpy", "PIL"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="anaochat", console=False,
          icon=str(ROOT / "build" / "anaochat.ico"), version=None)
coll = COLLECT(exe, a.binaries, a.datas, name="anaochat")
