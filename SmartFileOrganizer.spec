# PyInstaller build recipe:  pyinstaller SmartFileOrganizer.spec --noconfirm
# Produces dist/SmartFileOrganizer/ (one folder). Tesseract is copied next to the .exe afterwards.
from PyInstaller.utils.hooks import collect_data_files

datas = [("app/assets", "app/assets")]
for pkg in ("docx", "pptx", "reportlab", "qfluentwidgets", "jdatetime"):
    datas += collect_data_files(pkg)

excludes = [
    "tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtMultimedia", "PySide6.QtQuick",
    "PySide6.QtQml", "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtTest", "PySide6.QtDesigner", "matplotlib", "numpy.tests",
    "pytest", "scipy", "pandas", "IPython", "notebook", "sympy", "torch", "tensorflow", "cv2",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=["xlrd", "olefile", "jdatetime", "arabic_reshaper", "bidi.algorithm"],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SmartFileOrganizer",
    icon="app/assets/icon.ico",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="SmartFileOrganizer", upx=False)
