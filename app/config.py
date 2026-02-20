"""
config.py – アプリ全体の定数設定
"""
from pathlib import Path

# WhisperX モデル（精度最優先: large-v3 固定）
WHISPER_MODEL = "large-v3"

# 対応音声フォーマット
SUPPORTED_FILTER = "音声ファイル (*.mp3 *.m4a *.wav *.flac *.ogg)"
SUPPORTED_EXTENSIONS = (".mp3", ".m4a", ".wav", ".flac", ".ogg")

# デフォルト出力先（ユーザーホーム）
DEFAULT_OUTPUT_ROOT = str(Path.home())
