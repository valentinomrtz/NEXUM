# PyInstaller recipe: pyinstaller packaging.spec
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules

sys.path.insert(0, SPECPATH)      # collect_submodules must be able to import vj_visuals
datas = [("vj_visuals/shaders", "vj_visuals/shaders"), ("vj_visuals/assets", "vj_visuals/assets")]
binaries, hidden = [], collect_submodules("vj_visuals") + collect_submodules("OpenGL.platform") + ["glcontext", "rtmidi"]
for pkg in ("glfw", "imgui_bundle", "soundcard", "moderngl"):
    d, b, h = collect_all(pkg)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h

assert "vj_visuals.scenes.horizon" in hidden, "scene modules were not collected"

a = Analysis(["main.py"], pathex=["."], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "PIL", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="VJVisuals", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="VJVisuals")
