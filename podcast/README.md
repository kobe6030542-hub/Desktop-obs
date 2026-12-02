# 雙人 Podcast 產生器

把你的筆記、文章或 PDF，自動改寫成**兩位主持人對話**的 Podcast，並合成 MP3。

1. **Claude** 把原文改寫成口語化的雙人對話稿（`*.script.json`，可以手動修改）
2. **edge-tts**（免費）用兩種不同的聲音逐句唸出
3. 合併成一個 MP3

## 安裝（在你自己的電腦上）

```bash
cd podcast
python -m venv venv
source venv/bin/activate          # Windows：venv\Scripts\activate
pip install -r requirements.txt
```

設定 Claude API 金鑰（到 https://platform.claude.com 申請）：

```bash
export ANTHROPIC_API_KEY=你的金鑰        # Windows PowerShell：$env:ANTHROPIC_API_KEY="你的金鑰"
```

## 使用

```bash
python podcast.py 我的筆記.md                    # 產生 我的筆記.script.json + 我的筆記.mp3
python podcast.py 文章.pdf --minutes 5           # 目標 5 分鐘（PDF 需先 pip install pypdf）
python podcast.py 筆記.md --script-only          # 只產生對話稿，先檢查內容
python podcast.py --from-script 筆記.script.json # 改完稿後直接合成，不再花 API 費用
```

常用選項：

| 選項 | 說明 | 預設 |
|---|---|---|
| `--minutes` | 目標節目長度 | 10 |
| `--name-a` / `--name-b` | 主持人名字 | 小晨 / 阿哲 |
| `--voice-a` / `--voice-b` | edge-tts 聲音 | `zh-TW-HsiaoChenNeural` / `zh-TW-YunJheNeural` |
| `--rate` | 語速，例如 `+15%` | `+0%` |

查看所有中文聲音：`edge-tts --list-voices | grep zh-`

## 費用

- edge-tts：免費（使用微軟 Edge 瀏覽器的線上朗讀服務，需要網路）
- Claude：依字數計費，一篇幾千字的筆記通常只要幾塊台幣

## 在手機上收聽

### 方法一：直接傳到手機（最簡單）
把 MP3 傳到 LINE Keep、Google 雲端硬碟、iCloud 雲端硬碟或 Telegram「儲存的訊息」，在手機上點開就能播放。

### 方法二：做成可訂閱的 Podcast（推薦，有進度記憶、倍速、背景播放）
1. 把做好的一集加入訂閱源：
   ```bash
   python podcast/feed.py add 筆記.mp3 --title "第 1 集：Python 自動化入門"
   ```
   第一次執行會建立 `docs/podcast.json`，可以在裡面修改節目名稱和簡介。
2. 推送到 GitHub：`git add docs && git commit -m "新增一集" && git push`
3. 開啟 GitHub Pages（只需要做一次）：到倉庫的 Settings → Pages，Source 選「Deploy from a branch」，Branch 選 `main`，資料夾選 `/docs`。
4. 在手機上訂閱 `https://kobe6030542-hub.github.io/Desktop-obs/feed.xml`：
   - **iPhone（Apple Podcasts）**：資料庫 → 右上角「⋯」→「透過 URL 追蹤節目」→ 貼上網址
   - **iPhone / Android（Pocket Casts）**：搜尋欄直接貼上網址
   - **Android（AntennaPod）**：新增 Podcast → 透過 RSS 網址新增

之後每新增一集並推送，手機 App 就會自動出現新的一集。

> ⚠️ 這個倉庫是**公開**的，放在 `docs/` 裡的音檔任何人都聽得到。內容如果是私人筆記，請先把倉庫改成私人；但免費帳號的私人倉庫不能使用 GitHub Pages，這時請改用方法一。

## 只用手機製作（GitHub Actions 自動化）

不用開電腦：把筆記上傳到 `inbox/` 資料夾，GitHub 會自動產生一集並更新訂閱。

**一次性設定：** 到倉庫 Settings → Secrets and variables → Actions → New repository secret，
Name 填 `ANTHROPIC_API_KEY`，Secret 填你的 Claude API 金鑰。

**每次製作：**
1. 用手機瀏覽器打開 GitHub 倉庫的 `inbox` 資料夾
2. 點「Add file」→「Create new file」貼上文字（檔名例如 `第2集 Python 入門.md`），或選「Upload files」上傳 .md / .txt / .pdf
3. 按「Commit changes」
4. 約 3～5 分鐘後，Podcast App 就會出現新的一集（**檔名就是集數標題**）

到倉庫的 Actions 分頁可以看執行進度；處理完的筆記會移到 `inbox/done/`。
