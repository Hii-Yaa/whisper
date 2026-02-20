"""
transcribe.py – WhisperX をサブプロセスで実行する QThread ワーカー

シグナル一覧:
    log_message(str)        – ログ行を1行ずつ送出
    progress_changed(int)   – 進捗 0-100 を送出
    finished_ok(str)        – 正常完了: 出力 Markdown のパスを送出
    finished_err(str)       – エラー完了: エラーメッセージを送出
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from config import WHISPER_MODEL
from formatter import parse_whisperx_json, generate_markdown


class TranscribeWorker(QThread):
    log_message = Signal(str)
    progress_changed = Signal(int)
    finished_ok = Signal(str)
    finished_err = Signal(str)

    def __init__(self, params: dict, parent=None) -> None:
        super().__init__(parent)
        self.params = params
        self._abort = False

    # ------------------------------------------------------------------
    def abort(self) -> None:
        """呼び出し元スレッドから中止を要求する"""
        self._abort = True

    # ------------------------------------------------------------------
    def run(self) -> None:
        try:
            self._execute()
        except Exception as exc:  # noqa: BLE001
            self.finished_err.emit(f"予期しないエラーが発生しました:\n{exc}")

    # ------------------------------------------------------------------
    def _log(self, msg: str) -> None:
        self.log_message.emit(msg)

    def _progress(self, val: int) -> None:
        self.progress_changed.emit(val)

    # ------------------------------------------------------------------
    def _execute(self) -> None:  # noqa: C901
        p = self.params
        audio_path = Path(p["audio_file"])
        meeting_name: str = p["meeting_name"]
        meeting_date: str = p["meeting_date"]
        participants: str = p["participants"]
        pre_notes: str = p["pre_notes"]
        output_root = Path(p["output_root"])
        hf_token: str = p["hf_token"]
        copy_audio: bool = p["copy_audio"]

        # ── Step 1: ffmpeg 確認 ────────────────────────────────────────
        self._log(">>> ffmpeg を確認中...")
        if not shutil.which("ffmpeg"):
            self.finished_err.emit(
                "ffmpeg が見つかりません。\n\n"
                "以下からインストールし、PATH に追加してください:\n"
                "  https://ffmpeg.org/download.html\n\n"
                "Windows では PowerShell で以下のコマンドも使えます:\n"
                "  winget install --id=Gyan.FFmpeg -e"
            )
            return
        self._log("    ffmpeg: OK")
        self._progress(5)

        # ── Step 2: whisperx インポート確認 ───────────────────────────
        self._log(">>> whisperx を確認中...")
        check = subprocess.run(
            [sys.executable, "-c", "import whisperx"],
            capture_output=True,
            text=True,
        )
        if check.returncode != 0:
            self.finished_err.emit(
                "whisperx がインストールされていません。\n\n"
                "README の手順に従い、以下を実行してください:\n"
                "  pip install whisperx"
            )
            return
        self._log("    whisperx: OK")
        self._progress(10)

        # ── Step 3: 出力ディレクトリ作成 ──────────────────────────────
        safe_date = re.sub(r"[/.\s]", "-", meeting_date)
        safe_name = re.sub(r'[\\/:*?"<>|]', "_", meeting_name)
        folder_name = f"{safe_date}_{safe_name}"
        out_dir = output_root / "Meetings" / folder_name
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.finished_err.emit(f"出力フォルダの作成に失敗しました:\n{exc}")
            return
        self._log(f">>> 出力フォルダ: {out_dir}")
        self._progress(12)

        # ── Step 4: 音声コピー（オプション）───────────────────────────
        if copy_audio:
            dest_audio = out_dir / audio_path.name
            try:
                shutil.copy2(audio_path, dest_audio)
                self._log(f"    音声コピー完了: {dest_audio.name}")
            except OSError as exc:
                self._log(f"    [警告] 音声コピー失敗: {exc}")
        self._progress(15)

        # ── Step 5: WhisperX 実行 ──────────────────────────────────────
        self._log(f">>> WhisperX 起動 (モデル: {WHISPER_MODEL}) ...")
        self._progress(20)

        with tempfile.TemporaryDirectory() as tmpdir:
            cmd = [
                sys.executable, "-m", "whisperx",
                str(audio_path),
                "--model", WHISPER_MODEL,
                "--device", "cuda",
                "--compute_type", "float16",
                "--diarize",
                "--hf_token", hf_token,
                "--output_dir", tmpdir,
                "--output_format", "json",
                "--language", "ja",
            ]

            # ログにはトークンをマスク表示
            masked = [tok if tok != hf_token else "hf_***" for tok in cmd]
            self._log("    コマンド: " + " ".join(masked))

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                )
            except FileNotFoundError:
                self.finished_err.emit(
                    f"Python インタープリタが見つかりません:\n{sys.executable}"
                )
                return

            # ストリーミングでログ表示 + 進捗更新
            for line in proc.stdout:
                if self._abort:
                    proc.terminate()
                    self.finished_err.emit("処理がキャンセルされました。")
                    return
                stripped = line.rstrip()
                if stripped:
                    self._log(stripped)
                    # キーワードで進捗を大まかに更新
                    if "Performing diarization" in stripped:
                        self._progress(60)
                    elif "Assigning word speakers" in stripped:
                        self._progress(75)
                    elif "Saved" in stripped:
                        self._progress(78)

            proc.wait()

            if proc.returncode != 0:
                self.finished_err.emit(
                    f"WhisperX が終了コード {proc.returncode} で失敗しました。\n\n"
                    "よくある原因:\n"
                    "  - HuggingFace Token が無効または未設定\n"
                    "  - pyannote モデルの利用規約を未承諾\n"
                    "    (https://hf.co/pyannote/speaker-diarization-3.1)\n"
                    "  - CUDA / GPU が利用できない環境\n"
                    "  - 音声ファイルが破損または非対応フォーマット\n\n"
                    "詳細はログを確認してください。"
                )
                return

            self._progress(80)
            self._log(">>> WhisperX 完了")

            # ── Step 6: JSON 出力を検索 ───────────────────────────────
            json_files = list(Path(tmpdir).glob("*.json"))
            if not json_files:
                self.finished_err.emit(
                    "WhisperX の出力 JSON が見つかりませんでした。\n"
                    "ログを確認してください。"
                )
                return

            json_path = json_files[0]
            self._log(f"    出力 JSON: {json_path.name}")
            self._progress(85)

            # ── Step 7: Markdown 生成 & 保存 ──────────────────────────
            self._log(">>> 議事録を生成中...")
            try:
                segments = parse_whisperx_json(json_path)
            except Exception as exc:  # noqa: BLE001
                self.finished_err.emit(f"JSON の解析に失敗しました:\n{exc}")
                return

            md_content = generate_markdown(
                segments=segments,
                meeting_name=meeting_name,
                meeting_date=meeting_date,
                participants=participants,
                pre_notes=pre_notes,
                audio_filename=audio_path.name,
            )

            out_md = out_dir / "transcript.md"
            try:
                out_md.write_text(md_content, encoding="utf-8")
            except OSError as exc:
                self.finished_err.emit(f"Markdown の保存に失敗しました:\n{exc}")
                return

            self._log(f"    議事録保存: {out_md}")
            self._progress(100)
            self.finished_ok.emit(str(out_md))
