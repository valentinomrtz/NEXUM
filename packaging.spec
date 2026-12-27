# PyInstaller recipe: pyinstaller packaging.spec
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules

sys.path.insert(0, SPECPATH)      # collect_submodules must be able to import nexum
datas = [("nexum/shaders", "nexum/shaders"), ("nexum/assets", "nexum/assets")]
binaries, hidden = [], collect_submodules("nexum") + collect_submodules("OpenGL.platform") + ["glcontext", "rtmidi"]
for pkg in ("glfw", "imgui_bundle", "soundcard", "moderngl"):
    d, b, h = collect_all(pkg)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h

assert "nexum.scenes.horizon" in hidden, "scene modules were not collected"

a = Analysis(["main.py"], pathex=["."], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="NEXUM", console=False, icon="brand/nexum.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="NEXUM")
