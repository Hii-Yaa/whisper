# -*- mode: python ; coding: utf-8 -*-
# whisper_gui.spec – PyInstaller ビルド設定
#
# ビルド方法:
#   .venv\Scripts\activate
#   pyinstaller whisper_gui.spec
#
# 成果物: dist/WhisperXGUI/WhisperXGUI.exe

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# whisperx / pyannote が動的ロードするモジュールを明示的に収集
hidden_imports = (
    collect_submodules("whisperx")
    + collect_submodules("pyannote.audio")
    + collect_submodules("pyannote.core")
    + collect_submodules("pyannote.metrics")
    + collect_submodules("faster_whisper")
    + collect_submodules("transformers")
    + collect_submodules("torchaudio")
    + [
        "whisperx",
        "pyannote.audio",
        "faster_whisper",
        "torch",
        "torchaudio",
        "transformers",
        "huggingface_hub",
        "soundfile",
        "librosa",
        "ctranslate2",
    ]
)

datas = (
    collect_data_files("whisperx")
    + collect_data_files("pyannote.audio")
    + collect_data_files("faster_whisper")
    + collect_data_files("transformers")
)

a = Analysis(
    ["app/main.py"],
    pathex=["app"],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 不要なサイズの大きいモジュールを除外
        "matplotlib",
        "notebook",
        "IPython",
        "scipy.signal.bsplines",  # 重いが使わない
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="WhisperXGUI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    # デバッグ時は console=True に変更してエラーを確認
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon="app/icon.ico",  # アイコンを設定する場合はコメントアウトを外す
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="WhisperXGUI",
)
