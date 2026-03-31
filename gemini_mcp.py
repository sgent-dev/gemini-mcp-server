#!/usr/bin/env python3
"""Gemini API MCP Server - Claude Code から Gemini を直接呼び出せるようにする"""

import os
import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Gemini")

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-2.5-flash"


def _get_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise ValueError("環境変数 GEMINI_API_KEY が設定されていません。")
    return key


def _build_generation_config(
    temperature: float | None,
    max_output_tokens: int | None,
) -> dict:
    config = {}
    if temperature is not None:
        if not (0.0 <= temperature <= 2.0):
            raise ValueError("temperature は 0.0〜2.0 の範囲で指定してください。")
        config["temperature"] = temperature
    if max_output_tokens is not None:
        if max_output_tokens < 1:
            raise ValueError("max_output_tokens は 1 以上を指定してください。")
        config["maxOutputTokens"] = max_output_tokens
    return config


def _call_gemini(
    model: str,
    contents: list,
    system_instruction: str | None = None,
    temperature: float | None = None,
    max_output_tokens: int | None = None,
) -> str:
    url = f"{BASE_URL}/{model}:generateContent"
    headers = {"x-goog-api-key": _get_api_key()}
    body: dict = {"contents": contents}

    if system_instruction:
        body["systemInstruction"] = {
            "parts": [{"text": system_instruction}]
        }

    generation_config = _build_generation_config(temperature, max_output_tokens)
    if generation_config:
        body["generationConfig"] = generation_config

    response = requests.post(url, headers=headers, json=body, timeout=300)

    if not response.ok:
        raise RuntimeError(
            f"Gemini API エラー {response.status_code}: {response.text[:500]}"
        )

    data = response.json()
    candidates = data.get("candidates", [])

    if not candidates:
        # Safety filter や quota 超過でブロックされた場合
        block_reason = data.get("promptFeedback", {}).get("blockReason", "不明")
        return f"[応答なし] ブロック理由: {block_reason}"

    candidate = candidates[0]
    finish_reason = candidate.get("finishReason", "")

    if finish_reason == "SAFETY":
        ratings = candidate.get("safetyRatings", [])
        flagged = [r["category"] for r in ratings if r.get("blocked")]
        return f"[Safety filter によりブロック] カテゴリ: {', '.join(flagged)}"

    parts = candidate.get("content", {}).get("parts", [])
    if not parts:
        return f"[空の応答] finish_reason: {finish_reason}"

    return "".join(p.get("text", "") for p in parts)


@mcp.tool(annotations={"readOnlyHint": True, "idempotentHint": True})
def gemini_ask(
    prompt: str,
    model: str = DEFAULT_MODEL,
    system_instruction: str = "",
    temperature: float = -1.0,
    max_output_tokens: int = -1,
) -> str:
    """
    Gemini に1回質問して回答を返す。

    Args:
        prompt:             質問・指示の内容
        model:              使用するモデル（デフォルト: gemini-2.5-flash）
        system_instruction: システム指示（AIの役割・前提条件を設定する）。省略可
        temperature:        生成のランダム性 0.0〜2.0。-1 でデフォルト使用
        max_output_tokens:  最大出力トークン数。-1 でデフォルト使用
    """
    contents = [{"role": "user", "parts": [{"text": prompt}]}]
    return _call_gemini(
        model,
        contents,
        system_instruction=system_instruction or None,
        temperature=temperature if temperature >= 0 else None,
        max_output_tokens=max_output_tokens if max_output_tokens > 0 else None,
    )


@mcp.tool(annotations={"readOnlyHint": True, "idempotentHint": True})
def gemini_chat(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    system_instruction: str = "",
    temperature: float = -1.0,
    max_output_tokens: int = -1,
) -> str:
    """
    マルチターン会話形式で Gemini に質問する。

    Args:
        messages:           会話履歴のリスト。各要素は {"role": "user"|"model", "text": "..."} の形式
        model:              使用するモデル
        system_instruction: システム指示。省略可
        temperature:        生成のランダム性 0.0〜2.0。-1 でデフォルト使用
        max_output_tokens:  最大出力トークン数。-1 でデフォルト使用

    Example:
        messages=[
            {"role": "user", "text": "Pythonとは何ですか？"},
            {"role": "model", "text": "Pythonは..."},
            {"role": "user", "text": "では非同期処理について教えてください"}
        ]
    """
    if not messages:
        raise ValueError("messages は1件以上必要です。")

    contents = []
    for msg in messages:
        role = msg.get("role", "user")
        text = msg.get("text", "")
        if role not in ("user", "model"):
            raise ValueError(f"role は 'user' または 'model' のみ有効です（受け取った値: {role!r}）")
        if not text:
            raise ValueError("各メッセージに 'text' フィールドが必要です。")
        contents.append({"role": role, "parts": [{"text": text}]})

    # Gemini API は最後のメッセージが user である必要がある
    if contents[-1]["role"] != "user":
        raise ValueError("最後のメッセージは role='user' である必要があります。")

    return _call_gemini(
        model,
        contents,
        system_instruction=system_instruction or None,
        temperature=temperature if temperature >= 0 else None,
        max_output_tokens=max_output_tokens if max_output_tokens > 0 else None,
    )


@mcp.tool(annotations={"readOnlyHint": True, "idempotentHint": True})
def gemini_review_code(
    code: str,
    language: str = "",
    model: str = DEFAULT_MODEL,
    temperature: float = 0.2,
) -> str:
    """
    コードをGeminiにレビューさせ、改善点・問題点を返す。

    Args:
        code:        レビュー対象のコード
        language:    言語名（例: Python, C#）。省略可
        model:       使用するモデル
        temperature: 生成のランダム性（コードレビューはデフォルト 0.2 で安定出力）
    """
    lang_hint = f"言語: {language}\n" if language else ""
    prompt = f"""以下のコードをレビューしてください。
{lang_hint}
問題点・改善点・セキュリティリスクがあれば具体的に指摘し、修正例も示してください。

```
{code}
```"""
    contents = [{"role": "user", "parts": [{"text": prompt}]}]
    return _call_gemini(
        model,
        contents,
        system_instruction="あなたは経験豊富なソフトウェアエンジニアです。コードを詳細にレビューし、具体的な改善案を提示してください。",
        temperature=temperature,
    )


@mcp.tool(annotations={"readOnlyHint": True})
def gemini_list_models() -> str:
    """
    現在利用可能な Gemini モデルの一覧を返す（generateContent 対応のみ）。
    モデル名・表示名・入力トークン上限を表示する。
    """
    url = "https://generativelanguage.googleapis.com/v1beta/models"
    headers = {"x-goog-api-key": _get_api_key()}
    response = requests.get(url, headers=headers, timeout=30)

    if not response.ok:
        raise RuntimeError(
            f"モデル一覧の取得に失敗しました {response.status_code}: {response.text[:300]}"
        )

    models = [
        m for m in response.json().get("models", [])
        if "generateContent" in m.get("supportedGenerationMethods", [])
    ]

    if not models:
        return "利用可能なモデルが見つかりませんでした。"

    lines = []
    for m in models:
        name = m["name"]
        display = m.get("displayName", "")
        input_limit = m.get("inputTokenLimit", "不明")
        lines.append(f"{name}  ({display})  入力上限: {input_limit} tokens")

    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    # Windows環境でのUTF-8出力を保証
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    # CLI モード: --ask "プロンプト" で直接 Gemini に問い合わせ
    # --system "システム指示" でシステム指示を追加可能
    # --input ファイルパス でファイル内容をプロンプトの前に付加
    if "--ask" in sys.argv:
        idx = sys.argv.index("--ask")
        if idx + 1 >= len(sys.argv):
            print("Error: --ask の後にプロンプトを指定してください。", file=sys.stderr)
            sys.exit(1)
        prompt = sys.argv[idx + 1]

        system_instruction = None
        if "--system" in sys.argv:
            si_idx = sys.argv.index("--system")
            if si_idx + 1 < len(sys.argv):
                system_instruction = sys.argv[si_idx + 1]

        # --input でファイル内容をプロンプトに付加
        if "--input" in sys.argv:
            in_idx = sys.argv.index("--input")
            if in_idx + 1 < len(sys.argv):
                input_path = sys.argv[in_idx + 1]
                try:
                    with open(input_path, encoding="utf-8") as f:
                        file_content = f.read()
                    prompt = file_content + "\n\n" + prompt
                except FileNotFoundError:
                    print(f"Error: ファイルが見つかりません: {input_path}", file=sys.stderr)
                    sys.exit(1)

        temperature = None
        if "--temperature" in sys.argv:
            t_idx = sys.argv.index("--temperature")
            if t_idx + 1 < len(sys.argv):
                temperature = float(sys.argv[t_idx + 1])

        result = _call_gemini(
            DEFAULT_MODEL,
            [{"role": "user", "parts": [{"text": prompt}]}],
            system_instruction=system_instruction,
            temperature=temperature,
        )
        print(result)
    else:
        mcp.run()
