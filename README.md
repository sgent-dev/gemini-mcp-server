# gemini-mcp-server

Claude Code から Gemini API を直接呼び出すための MCP サーバー。

## できること

Claude Code の中から以下のツールが使えるようになる。

- `gemini_ask` — 単発の質問
- `gemini_chat` — マルチターンの会話
- `gemini_review_code` — コードレビュー
- `gemini_list_models` — 利用可能なモデル一覧

## セットアップ

### 1. Gemini API キーの取得

[Google AI Studio](https://aistudio.google.com/) で API キーを発行し、環境変数に設定する。

```powershell
# Windows (PowerShell)
[System.Environment]::SetEnvironmentVariable("GEMINI_API_KEY", "YOUR_KEY", "User")
```

```bash
# Linux / macOS
export GEMINI_API_KEY="YOUR_KEY"
```

### 2. Python 依存のインストール

```bash
pip install -r requirements.txt
```

### 3. Claude Code に MCP サーバーを登録

Claude Code の設定ファイル（`~/.claude.json` またはプロジェクトの `.claude.json`）に以下を追加する。

```json
{
  "mcpServers": {
    "gemini": {
      "command": "python",
      "args": ["C:/path/to/gemini_mcp.py"]
    }
  }
}
```

API キーはシステムの環境変数で設定済みであれば、`env` フィールドは不要。
環境変数が未設定の場合のみ `"env": {"GEMINI_API_KEY": "YOUR_KEY"}` を追加する。

> **注意:** `.claude.json` に API キーを書いた場合、そのファイルを git にコミットしないこと。本リポジトリの `.gitignore` で除外済み。

## CLI モード

MCP サーバーとしてだけでなく、コマンドラインから直接 Gemini に問い合わせることもできる。

```bash
# 単発の質問
python gemini_mcp.py --ask "Pythonの非同期処理について教えて"

# ファイル内容を添えて質問
python gemini_mcp.py --input src/main.py --ask "このコードの改善点は？"

# システム指示を追加
python gemini_mcp.py --system "あなたはコードレビュアーです" --ask "このコードをレビューして"
```

## ブログ記事

このリポジトリの背景や開発の経緯は、以下の記事で紹介しています。

<!-- TODO: 記事公開後にURLを追加 -->

## ライセンス

MIT
