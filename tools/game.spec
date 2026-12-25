# PyInstaller recipe for the Mac app. Run from the project folder:
#   uv run pyinstaller --noconfirm tools/game.spec
from pathlib import Path

ROOT = Path(SPECPATH).parent
NAME = "Fighting Game Test"

analysis = Analysis(
    [str(ROOT / "game" / "main.py")],
    pathex=[str(ROOT)],
    datas=[
        (str(ROOT / "data" / "combat.json"), "data"),
        (str(ROOT / "render" / "shaders"), "render/shaders"),
        (str(ROOT / "render" / "sprites"), "render/sprites"),
    ],
    hiddenimports=["glcontext"],  # ModernGL loads this by name while running
    excludes=["tkinter", "pytest", "pydantic"],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name=NAME,
    console=False,
    target_arch="arm64",
)
app = BUNDLE(
    COLLECT(exe, analysis.binaries, analysis.datas, name=NAME),
    name=f"{NAME}.app",
    bundle_identifier="local.fightinggame.test",
    info_plist={"NSHighResolutionCapable": True, "LSMinimumSystemVersion": "14.0"},
)
