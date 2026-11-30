#!/usr/bin/env python3
"""雙人 Podcast 產生器：把文字檔改寫成兩位主持人的對話，再用 edge-tts 合成 MP3。

流程：
  1. 讀取輸入檔（.txt / .md / .pdf）
  2. 用 Claude 改寫成雙人對話稿（存成 JSON，可手動修改）
  3. 用 edge-tts 逐句合成語音，兩位主持人用不同聲音
  4. 合併成一個 MP3

用法：
  python podcast.py 筆記.md                       # 完整流程
  python podcast.py 筆記.md --script-only         # 只產生對話稿
  python podcast.py --from-script 筆記.script.json # 用（修改過的）對話稿直接合成
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

# 台灣中文聲音（可用 `edge-tts --list-voices | grep zh-` 查看全部）
DEFAULT_VOICE_A = "zh-TW-HsiaoChenNeural"  # 女聲
DEFAULT_VOICE_B = "zh-TW-YunJheNeural"     # 男聲

MODEL = "claude-opus-5-5"


class Line(BaseModel):
    speaker: Literal["A", "B"] = Field(description="A = 主持人一，B = 主持人二")
    text: str = Field(description="這一句要唸出來的台詞，口語化、不含 Markdown 或程式碼")


class Script(BaseModel):
    title: str
    lines: list[Line]


SYSTEM_PROMPT = """你是一位 Podcast 編劇，負責把使用者提供的資料改寫成兩位主持人的繁體中文（台灣用語）對話節目稿。

主持人：
- A（{name_a}）：主導節目，負責拋出主題、整理重點。
- B（{name_b}）：好奇的搭檔，會提問、舉生活例子、偶爾開玩笑，幫聽眾問出「所以這有什麼用？」。

寫作要求：
- 這是要「用聽的」：句子簡短口語，避免列點、表格、網址、程式碼；遇到程式碼就用白話解釋它在做什麼。
- 內容忠於原文，不要捏造原文沒有的事實或數據。
- 開頭用一兩句帶入主題，結尾整理三個重點並道別。
- 每句台詞不超過約 80 字，兩人自然輪流。
- 長度目標：約 {minutes} 分鐘（約每分鐘 250 字）。"""


def read_source(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            sys.exit("讀取 PDF 需要 pypdf：pip install pypdf")
        reader = PdfReader(str(path))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    return path.read_text(encoding="utf-8")


def write_script(source: str, minutes: int, name_a: str, name_b: str) -> Script:
    import anthropic

    client = anthropic.Anthropic()  # 從環境變數 ANTHROPIC_API_KEY 讀取金鑰
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # 若主模型拒答，伺服器自動改用備援模型
        output_config={"effort": "medium"},
        system=SYSTEM_PROMPT.format(name_a=name_a, name_b=name_b, minutes=minutes),
        messages=[{
            "role": "user",
            "content": f"<source>\n{source}\n</source>\n\n請把上面的資料改寫成雙人 Podcast 對話稿。",
        }],
        output_format=Script,
    )
    if response.stop_reason == "refusal":
        sys.exit("模型拒絕處理這份內容。")
    if response.stop_reason == "max_tokens":
        sys.exit("對話稿太長被截斷了，請縮短 --minutes 或把輸入檔拆小。")
    if response.parsed_output is None:
        sys.exit("無法解析模型回傳的對話稿。")
    return response.parsed_output


async def synthesize(script: Script, out_path: Path, voice_a: str, voice_b: str, rate: str) -> None:
    import edge_tts

    voices = {"A": voice_a, "B": voice_b}
    with tempfile.TemporaryDirectory() as tmp:
        parts: list[Path] = []
        for i, line in enumerate(script.lines):
            part = Path(tmp) / f"{i:04d}.mp3"
            await edge_tts.Communicate(line.text, voices[line.speaker], rate=rate).save(str(part))
            parts.append(part)
            print(f"\r合成中 {i + 1}/{len(script.lines)}", end="", flush=True)
        print()
        # edge-tts 每段輸出格式相同，直接串接即可成為一個可播放的 MP3
        with out_path.open("wb") as out:
            for part in parts:
                out.write(part.read_bytes())


def main() -> None:
    ap = argparse.ArgumentParser(description="把文字檔轉成雙人 Podcast MP3")
    ap.add_argument("input", nargs="?", type=Path, help="輸入檔（.txt / .md / .pdf）")
    ap.add_argument("-o", "--output", type=Path, help="輸出 MP3 路徑（預設與輸入檔同名）")
    ap.add_argument("--from-script", type=Path, help="略過 AI 改寫，直接用現有的對話稿 JSON 合成")
    ap.add_argument("--script-only", action="store_true", help="只產生對話稿，不合成語音")
    ap.add_argument("--minutes", type=int, default=10, help="目標節目長度（分鐘），預設 10")
    ap.add_argument("--name-a", default="小晨", help="主持人 A 的名字")
    ap.add_argument("--name-b", default="阿哲", help="主持人 B 的名字")
    ap.add_argument("--voice-a", default=DEFAULT_VOICE_A)
    ap.add_argument("--voice-b", default=DEFAULT_VOICE_B)
    ap.add_argument("--rate", default="+0%", help="語速，例如 +10%% 或 -10%%")
    args = ap.parse_args()

    if args.from_script:
        script = Script.model_validate_json(args.from_script.read_text(encoding="utf-8"))
        base = args.from_script.with_suffix("").with_suffix("")
    elif args.input:
        source = read_source(args.input)
        if not source.strip():
            sys.exit("輸入檔沒有可讀的文字。")
        print(f"正在用 Claude 改寫成對話稿（{len(source)} 字）…")
        script = write_script(source, args.minutes, args.name_a, args.name_b)
        base = args.input.with_suffix("")
        script_path = base.with_suffix(".script.json")
        script_path.write_text(script.model_dump_json(indent=2), encoding="utf-8")
        print(f"對話稿已存到 {script_path}（共 {len(script.lines)} 句）")
    else:
        ap.error("請提供輸入檔，或使用 --from-script")

    if args.script_only:
        return

    out_path = args.output or base.with_suffix(".mp3")
    asyncio.run(synthesize(script, out_path, args.voice_a, args.voice_b, args.rate))
    print(f"完成：{out_path}")


if __name__ == "__main__":
    main()
