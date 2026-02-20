# WhisperX 議事録ジェネレーター

ローカル GPU で WhisperX を動かし、mp3/m4a ファイルから
**話者分離 + タイムスタンプ付き Markdown 議事録**を自動生成する Windows GUI アプリです。

---

## 機能

- PySide6 (Qt) によるネイティブ GUI
- WhisperX `large-v3` モデルで高精度文字起こし（日本語対応）
- pyannote.audio による話者分離（Speaker Diarization）
- 出力フォーマット例:

  ```
  [00:01:20] 話者A    テキスト
  [00:01:32] 話者B    テキスト
  ```

- 処理中はリアルタイムでログ表示・進捗バー更新
- 音声ファイルのコピー ON/OFF オプション
- ffmpeg / whisperx の有無を起動時にチェックしてメッセージ表示

---

## システム要件

| 項目 | 要件 |
|------|------|
| OS | Windows 10 / 11 (64-bit) |
| Python | 3.10 以上 (3.11 推奨) |
| GPU | NVIDIA GPU（CUDA 12.x 対応）、VRAM 8GB 以上推奨 |
| CUDA | CUDA Toolkit 12.1 以上 |
| ffmpeg | PATH が通っている必要あり |
| HuggingFace | アカウントとアクセストークン（無料）|

> **CPU のみの環境では動作しません。**
> `large-v3` モデルは GPU 専用設定 (`--device cuda --compute_type float16`) で実行されます。

---

## 環境構築

### 1. ffmpeg をインストール

```powershell
# winget を使う場合（管理者不要）
winget install --id=Gyan.FFmpeg -e

# または https://ffmpeg.org/download.html から手動インストールし
# インストール先の bin/ フォルダを PATH に追加してください
```

確認:
```powershell
ffmpeg -version
```

---

### 2. Python 仮想環境を作成

```powershell
python -m venv .venv
.venv\Scripts\activate
```

---

### 3. PyTorch (CUDA 版) をインストール

> pip の `requirements.txt` には含まれていません。**先にこの手順を実行してください。**

```powershell
# CUDA 12.1 用（12.x 系全般に対応）
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

CUDA バージョンが異なる場合は [PyTorch 公式](https://pytorch.org/get-started/locally/) を参照してください。

---

### 4. WhisperX とその他依存をインストール

```powershell
pip install -r requirements.txt
```

> `whisperx` のインストールには `pyannote.audio`、`faster-whisper`、`transformers` 等が
> 自動的に追加されます。

---

### 5. HuggingFace Token の取得と利用規約承諾

話者分離（Speaker Diarization）には pyannote モデルの利用規約承諾が必要です。

1. [HuggingFace](https://huggingface.co/) でアカウント作成
2. [設定 → Access Tokens](https://huggingface.co/settings/tokens) で **Read** トークンを生成
3. 以下のモデルページで利用規約に同意（"Agree and access repository" ボタン）:
   - https://huggingface.co/pyannote/speaker-diarization-3.1
   - https://huggingface.co/pyannote/segmentation-3.0

トークンは GUI の「HuggingFace Token」欄に貼り付けてください（保存はされません）。

---

## 実行方法

```powershell
# 仮想環境を有効化してから
.venv\Scripts\activate

python app/main.py
```

### 使い方

1. **音声ファイル** – mp3 または m4a ファイルを選択
2. **会議名** – 議事録のタイトル（フォルダ名にも使われます）
3. **日程** – `YYYY-MM-DD` 形式で入力（デフォルトは今日）
4. **参加者** – カンマ区切りで入力（任意）
5. **事前メモ** – 議題・補足情報など（任意）
6. **出力フォルダ** – Meetings フォルダの親ディレクトリを選択
7. **HuggingFace Token** – 取得したトークンを貼り付け
8. **音声コピー** – チェックすると音声ファイルを出力フォルダにコピー
9. **▶ 開始** ボタンをクリック

### 出力先

```
{出力フォルダ}/
└── Meetings/
    └── YYYY-MM-DD_会議名/
        ├── transcript.md   <- 議事録（Markdown）
        └── audio.mp3       <- 音声（コピーONの場合）
```

---

## GPU 要件の詳細

| 設定 | 値 |
|------|----|
| `--device` | `cuda` |
| `--compute_type` | `float16` |
| モデル | `large-v3` |
| 必要 VRAM（目安） | 8GB 以上（12GB 推奨） |

VRAM が不足する場合は `app/config.py` の `WHISPER_MODEL` を `medium` や `small` に変更するか、
`app/transcribe.py` の `--compute_type` を `int8` に変更してください。

---

## PyInstaller による exe 化

> **注意**: PyTorch + WhisperX + PySide6 を同梱するため、出力フォルダは数 GB になります。
> モデルのダウンロードはランタイム時に行われるため、初回起動時にネット接続が必要です。

### 手順

```powershell
# 仮想環境を有効化
.venv\Scripts\activate

# ビルド
pyinstaller whisper_gui.spec
```

成功すると `dist/WhisperXGUI/` フォルダが生成されます。
`dist/WhisperXGUI/WhisperXGUI.exe` をダブルクリックで起動できます。

### トラブルシューティング（exe 化）

| 症状 | 対処 |
|------|------|
| `ModuleNotFoundError: whisperx` | `hiddenimports` に `whisperx` を追加済み。ビルド環境で `import whisperx` が通るか確認 |
| CUDA DLL が見つからない | `--collect-binaries torch` を spec に追加、または CUDA Toolkit を実行環境にインストール |
| 起動時に真っ黒ウィンドウ | `console=True` でデバッグ実行してエラー確認 |

---

## プロジェクト構成

```
whisper/
├── app/
│   ├── main.py          # エントリーポイント
│   ├── ui.py            # PySide6 メインウィンドウ
│   ├── transcribe.py    # WhisperX 実行ワーカー (QThread)
│   ├── formatter.py     # Markdown 生成
│   └── config.py        # 定数設定
├── whisper_gui.spec     # PyInstaller ビルド設定
├── requirements.txt
└── README.md
```

---

## ライセンス

本ソフトウェアは MIT ライセンスで提供します。
WhisperX・pyannote.audio の各ライセンスについては各プロジェクトのリポジトリをご参照ください。
