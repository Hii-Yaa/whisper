"""
ui.py – PySide6 メインウィンドウ

レイアウト概要:
    ┌─────────────────────────────────┐
    │  [入力設定] GroupBox             │
    │   音声ファイル  [________] [参照] │
    │   会議名       [________]        │
    │   日程         [________]        │
    │   参加者       [________]        │
    │   事前メモ     [________]        │
    │   出力フォルダ [________] [参照] │
    │   HF Token    [••••••••]        │
    │   □ 音声コピー                   │
    ├─────────────────────────────────┤
    │  [▶ 開始]  [■ 中止]             │
    │  ████████░░░░░░░░░░░  80%       │
    ├─────────────────────────────────┤
    │  [ログ] GroupBox                 │
    │   ...                            │
    └─────────────────────────────────┘
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from config import DEFAULT_OUTPUT_ROOT, SUPPORTED_FILTER
from transcribe import TranscribeWorker


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("WhisperX 議事録ジェネレーター")
        self.setMinimumSize(820, 740)
        self._worker: TranscribeWorker | None = None
        self._setup_ui()

    # ──────────────────────────────────────────────────────────────────
    # UI 構築
    # ──────────────────────────────────────────────────────────────────
    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)
        root.setContentsMargins(12, 12, 12, 12)

        splitter = QSplitter(Qt.Vertical)
        root.addWidget(splitter)

        # ── 上部: 入力フォーム ─────────────────────────────────────────
        top = QWidget()
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(8)

        form_group = QGroupBox("入力設定")
        form = QFormLayout(form_group)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)

        # 音声ファイル
        self.audio_edit = QLineEdit()
        self.audio_edit.setPlaceholderText("mp3 / m4a ファイルを選択...")
        btn_audio = QPushButton("参照")
        btn_audio.setFixedWidth(64)
        btn_audio.clicked.connect(self._browse_audio)
        audio_row = _hbox(self.audio_edit, btn_audio)
        form.addRow("音声ファイル *", audio_row)

        # 会議名
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("例: 週次定例ミーティング")
        form.addRow("会議名 *", self.name_edit)

        # 日程
        self.date_edit = QLineEdit()
        self.date_edit.setPlaceholderText("YYYY-MM-DD")
        self.date_edit.setText(date.today().isoformat())
        form.addRow("日程 *", self.date_edit)

        # 参加者
        self.participants_edit = QLineEdit()
        self.participants_edit.setPlaceholderText("例: 田中, 鈴木, 佐藤")
        form.addRow("参加者", self.participants_edit)

        # 事前メモ
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("議題・事前共有事項など（任意）")
        self.notes_edit.setMaximumHeight(80)
        self.notes_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        form.addRow("事前メモ", self.notes_edit)

        # 出力フォルダ
        self.out_edit = QLineEdit()
        self.out_edit.setPlaceholderText("出力先フォルダ")
        self.out_edit.setText(DEFAULT_OUTPUT_ROOT)
        btn_out = QPushButton("参照")
        btn_out.setFixedWidth(64)
        btn_out.clicked.connect(self._browse_output)
        out_row = _hbox(self.out_edit, btn_out)
        form.addRow("出力フォルダ *", out_row)

        # HuggingFace Token
        self.token_edit = QLineEdit()
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.token_edit.setPlaceholderText("hf_xxxxxxxxxxxxxxxxxxxx")
        hf_hint = QLabel(
            '<a href="https://huggingface.co/settings/tokens">HF Token を取得</a>'
            " ／ pyannote モデルの利用規約承諾が必要です"
        )
        hf_hint.setOpenExternalLinks(True)
        hf_hint.setStyleSheet("color: #888; font-size: 11px;")
        token_col = QVBoxLayout()
        token_col.setSpacing(2)
        token_col.addWidget(self.token_edit)
        token_col.addWidget(hf_hint)
        token_widget = QWidget()
        token_widget.setLayout(token_col)
        form.addRow("HuggingFace Token *", token_widget)

        # 音声コピーオプション
        self.copy_check = QCheckBox("音声ファイルを出力フォルダにコピーする")
        self.copy_check.setChecked(True)
        form.addRow("", self.copy_check)

        top_layout.addWidget(form_group)

        # ── 開始 / 中止ボタン ──────────────────────────────────────────
        self.start_btn = QPushButton("▶  開始")
        self.start_btn.setFixedHeight(38)
        self.start_btn.setDefault(True)
        self.start_btn.clicked.connect(self._on_start)

        self.cancel_btn = QPushButton("■  中止")
        self.cancel_btn.setFixedHeight(38)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.cancel_btn)
        top_layout.addLayout(btn_row)

        # プログレスバー
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        top_layout.addWidget(self.progress_bar)

        splitter.addWidget(top)

        # ── 下部: ログエリア ───────────────────────────────────────────
        log_group = QGroupBox("ログ")
        log_layout = QVBoxLayout(log_group)
        log_layout.setContentsMargins(6, 6, 6, 6)
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFont(QFont("Consolas", 9))
        self.log_edit.setLineWrapMode(QTextEdit.NoWrap)
        log_layout.addWidget(self.log_edit)
        splitter.addWidget(log_group)

        splitter.setSizes([520, 220])

    # ──────────────────────────────────────────────────────────────────
    # ファイル選択ダイアログ
    # ──────────────────────────────────────────────────────────────────
    def _browse_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "音声ファイルを選択", "", SUPPORTED_FILTER
        )
        if path:
            self.audio_edit.setText(path)

    def _browse_output(self) -> None:
        current = self.out_edit.text() or DEFAULT_OUTPUT_ROOT
        path = QFileDialog.getExistingDirectory(self, "出力フォルダを選択", current)
        if path:
            self.out_edit.setText(path)

    # ──────────────────────────────────────────────────────────────────
    # バリデーション
    # ──────────────────────────────────────────────────────────────────
    def _validate(self) -> bool:
        errors: list[str] = []

        audio = self.audio_edit.text().strip()
        if not audio:
            errors.append("・音声ファイルを選択してください。")
        elif not Path(audio).exists():
            errors.append("・指定した音声ファイルが存在しません。")

        if not self.name_edit.text().strip():
            errors.append("・会議名を入力してください。")

        if not self.date_edit.text().strip():
            errors.append("・日程を入力してください。")

        if not self.out_edit.text().strip():
            errors.append("・出力フォルダを指定してください。")

        if not self.token_edit.text().strip():
            errors.append("・HuggingFace Token を入力してください。")

        if errors:
            QMessageBox.warning(
                self,
                "入力エラー",
                "以下の項目を確認してください:\n\n" + "\n".join(errors),
            )
            return False
        return True

    # ──────────────────────────────────────────────────────────────────
    # 開始 / 中止
    # ──────────────────────────────────────────────────────────────────
    def _on_start(self) -> None:
        if not self._validate():
            return

        self.log_edit.clear()
        self.progress_bar.setValue(0)
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)

        params = {
            "audio_file": self.audio_edit.text().strip(),
            "meeting_name": self.name_edit.text().strip(),
            "meeting_date": self.date_edit.text().strip(),
            "participants": self.participants_edit.text().strip(),
            "pre_notes": self.notes_edit.toPlainText(),
            "output_root": self.out_edit.text().strip(),
            "hf_token": self.token_edit.text().strip(),
            "copy_audio": self.copy_check.isChecked(),
        }

        self._worker = TranscribeWorker(params, parent=self)
        self._worker.log_message.connect(self._append_log)
        self._worker.progress_changed.connect(self.progress_bar.setValue)
        self._worker.finished_ok.connect(self._on_success)
        self._worker.finished_err.connect(self._on_error)
        self._worker.start()

    def _on_cancel(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.abort()
            self._append_log("[中止リクエスト送信 - 現在の処理が終わり次第停止します]")
        self.cancel_btn.setEnabled(False)

    # ──────────────────────────────────────────────────────────────────
    # ログ / 完了コールバック
    # ──────────────────────────────────────────────────────────────────
    def _append_log(self, msg: str) -> None:
        self.log_edit.append(msg)
        self.log_edit.moveCursor(QTextCursor.End)

    def _on_success(self, out_path: str) -> None:
        self._reset_buttons()
        self._append_log(f"\n完了 → {out_path}")
        QMessageBox.information(
            self,
            "完了",
            f"議事録を生成しました。\n\n{out_path}",
        )

    def _on_error(self, msg: str) -> None:
        self._reset_buttons()
        self._append_log(f"\n[エラー] {msg}")
        QMessageBox.critical(self, "エラー", msg)

    def _reset_buttons(self) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    # ──────────────────────────────────────────────────────────────────
    # ウィンドウを閉じるときにワーカーを停止
    # ──────────────────────────────────────────────────────────────────
    def closeEvent(self, event) -> None:  # noqa: N802
        if self._worker and self._worker.isRunning():
            self._worker.abort()
            self._worker.wait(3000)  # 最大 3 秒待機
        event.accept()


# ──────────────────────────────────────────────────────────────────────
# ユーティリティ
# ──────────────────────────────────────────────────────────────────────
def _hbox(*widgets: QWidget) -> QWidget:
    """ウィジェット列を横並びにして QWidget として返す"""
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    for w in widgets:
        layout.addWidget(w)
    return container
