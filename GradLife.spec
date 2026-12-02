# PyInstaller 빌드 설정: 실행 파일 하나(dist/GradLife.exe)를 만든다.
# 사용법: py -m PyInstaller GradLife.spec
# data/와 assets/를 실행 파일 안에 함께 넣는다. 저장 파일은 실행 파일 옆에 생긴다.

a = Analysis(
    ["main.py"],
    datas=[("data", "data"), ("assets", "assets")],
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="GradLife",
    console=False,   # 콘솔 창 없이 게임 창만 띄운다
    upx=False,
)