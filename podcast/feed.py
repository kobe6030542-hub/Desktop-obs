#!/usr/bin/env python3
"""把產生好的 MP3 加入 Podcast RSS 訂閱源，放到 GitHub Pages 後就能在手機的 Podcast App 訂閱。

用法：
  python feed.py add 筆記.mp3 --title "第 1 集：Python 自動化入門"
  python feed.py build        # 只重新產生 feed.xml

會產生：
  docs/episodes/<檔名>.mp3   節目音檔
  docs/episodes.json         節目清單（可手動編輯）
  docs/feed.xml              RSS 訂閱網址指向這個檔案
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
EPISODES_DIR = DOCS / "episodes"
INDEX = DOCS / "episodes.json"
CONFIG = DOCS / "podcast.json"

DEFAULT_CONFIG = {
    "title": "我的自動化 Podcast",
    "description": "用 AI 把筆記變成雙人對話節目。",
    "author": "我",
    "site_url": "https://kobe6030542-hub.github.io/Desktop-obs",
    "language": "zh-tw",
}


def load_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def duration_seconds(mp3: Path) -> int | None:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return round(float(out))
    except (OSError, subprocess.CalledProcessError, ValueError):
        return None


def build_feed() -> Path:
    cfg = {**DEFAULT_CONFIG, **load_json(CONFIG, {})}
    if not CONFIG.exists():
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    base = cfg["site_url"].rstrip("/")
    episodes = load_json(INDEX, [])

    items = []
    for ep in reversed(episodes):  # 最新的在最上面
        url = f"{base}/episodes/{quote(ep['file'])}"
        duration = f"<itunes:duration>{ep['duration']}</itunes:duration>" if ep.get("duration") else ""
        items.append(f"""    <item>
      <title>{escape(ep['title'])}</title>
      <description>{escape(ep.get('description', ''))}</description>
      <enclosure url="{escape(url)}" length="{ep['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">{escape(ep['file'])}</guid>
      <pubDate>{ep['pub_date']}</pubDate>
      {duration}
    </item>""")

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <atom:link href="{escape(base)}/feed.xml" rel="self" type="application/rss+xml"/>
    <title>{escape(cfg['title'])}</title>
    <link>{escape(base)}</link>
    <description>{escape(cfg['description'])}</description>
    <language>{escape(cfg['language'])}</language>
    <itunes:author>{escape(cfg['author'])}</itunes:author>
    <itunes:explicit>false</itunes:explicit>
    <itunes:image href="{escape(base)}/cover.jpg"/>
    <image><url>{escape(base)}/cover.jpg</url><title>{escape(cfg['title'])}</title><link>{escape(base)}</link></image>
    <itunes:category text="Education"/>
{chr(10).join(items)}
  </channel>
</rss>
"""
    feed = DOCS / "feed.xml"
    feed.write_text(xml, encoding="utf-8")
    (DOCS / ".nojekyll").touch()
    return feed


def add_episode(mp3: Path, title: str, description: str) -> None:
    EPISODES_DIR.mkdir(parents=True, exist_ok=True)
    dest = EPISODES_DIR / mp3.name
    if dest.resolve() != mp3.resolve():
        shutil.copy2(mp3, dest)
    episodes = [ep for ep in load_json(INDEX, []) if ep["file"] != dest.name]
    episodes.append({
        "file": dest.name,
        "title": title,
        "description": description,
        "bytes": dest.stat().st_size,
        "duration": duration_seconds(dest),
        "pub_date": format_datetime(datetime.now(timezone.utc)),
    })
    INDEX.write_text(json.dumps(episodes, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="管理 Podcast RSS 訂閱源")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="加入一集")
    add.add_argument("mp3", type=Path)
    add.add_argument("--title", required=True)
    add.add_argument("--description", default="")
    sub.add_parser("build", help="重新產生 feed.xml")
    args = ap.parse_args()

    DOCS.mkdir(exist_ok=True)
    if args.cmd == "add":
        add_episode(args.mp3, args.title, args.description)
    feed = build_feed()
    cfg = {**DEFAULT_CONFIG, **load_json(CONFIG, {})}
    print(f"已更新 {feed}")
    print(f"推送到 GitHub 後，訂閱網址：{cfg['site_url'].rstrip('/')}/feed.xml")


if __name__ == "__main__":
    main()
