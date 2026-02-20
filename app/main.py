"""
main.py – アプリケーションエントリーポイント

実行方法:
    python app/main.py
"""
import sys
from pathlib import Path

# app/ を sys.path に追加（PyInstaller でも動くよう絶対パスで指定）
_APP_DIR = Path(__file__).parent.resolve()
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from ui import MainWindow


def main() -> None:
    # High-DPI 対応
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("WhisperX 議事録ジェネレーター")
    app.setOrganizationName("local")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
