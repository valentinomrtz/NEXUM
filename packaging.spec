# PyInstaller recipe: pyinstaller packaging.spec
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [("vj_visuals/shaders", "vj_visuals/shaders"), ("vj_visuals/assets", "vj_visuals/assets")]
binaries, hidden = [], collect_submodules("vj_visuals") + collect_submodules("OpenGL.platform") + ["glcontext"]
for pkg in ("glfw", "imgui_bundle", "soundcard", "moderngl"):
    d, b, h = collect_all(pkg)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h

a = Analysis(["main.py"], pathex=["."], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "PIL", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="VJVisuals", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="VJVisuals")
