from PyInstaller.utils.hooks import collect_all

binaries = []
datas = [("jarvis/assets", "jarvis/assets")]
hiddenimports = [
    "pyttsx3.drivers.sapi5",
    "edge_tts",
    "PySide6.QtMultimedia",
    "win32com.client",
    "win32timezone",
    "comtypes.gen.UIAutomationClient",
]

for package in ("playwright", "keyring.backends"):
    package_binaries, package_datas, package_hiddenimports = collect_all(package)
    binaries += package_binaries
    datas += package_datas
    hiddenimports += package_hiddenimports

analysis = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["keyboard"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="JARVIS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon="jarvis/assets/icon.ico",
)
collection = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="JARVIS",
)
