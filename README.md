# Horoscope Shorts

將你嘅 16:9 星座 podcast（audio + VTuber）自動切成 YouTube Shorts（9:16）。

## 你需要準備

1. **Premiere export 一條完整 mp4**（16:9，同 project 對齊）
2. **完整 SRT 字幕**（同一集）
3. **FFmpeg** 已安裝

## 安裝

```powershell
cd "C:\Users\MHS Admin\horoscope-shorts"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 用法

### 第一步：只分析（唔 render）

睇下會切出幾多條 Shorts、每條幾時開始/結束：

```powershell
python src\main.py analyze `
  --srt "D:\path\to\episode.srt" `
  --video "D:\path\to\episode.mp4" `
  --output output\analysis
```

會產生：
- `clips.json` — 全部 Shorts 時間表
- `premiere_markers.csv` — 可參考手動加 marker

### 第二步：批量 render Shorts

```powershell
python src\main.py render `
  --video "D:\path\to\episode.mp4" `
  --srt "D:\path\to\episode.srt" `
  --output output\shorts
```

只出某幾個星座：

```powershell
python src\main.py render `
  --video "D:\path\to\episode.mp4" `
  --srt "D:\path\to\episode.srt" `
  --only aries leo scorpio `
  --output output\shorts
```

## Premiere 建議 workflow

1. 照常喺 Premiere 剪好 16:9 長片
2. **Export mp4**（H.264, 1920x1080）
3. **Export SRT**（File → Export → Subtitles，或你用嘅字幕 workflow）
4. 跑 `analyze` 檢查分段啱唔啱
5. 調整 `config.yaml` 入面星座關鍵字（要同你 SRT 用字一致）
6. 跑 `render` 出 9:16 Shorts
7. 有問題嘅 clip 先返 Premiere 微調

## VTuber crop 位置

`config.yaml`：

```yaml
vtuber_position: center   # left | center | right
# 或者自己指定 pixel：
# crop_x_offset: 656
```

- **VTuber 喺畫面中間** → `center`（預設）
- **VTuber 偏左/右** → 改 `left` / `right`
- **要精準** → export 一帧 screenshot，量 VTuber 中心 x 座標，設 `crop_x_offset`

## 點樣分段

腳本會掃 SRT，搵每個星座第一次出現嘅字幕，自動切：

- `general` — 開場到第一個星座之前
- `aries` … `pisces` — 12 個星座各自一段
- 超過 60 秒會按字幕自然斷點再拆做 part1/part2

## 上傳 YouTube Shorts 提示

標題格式建議：`天蠍座｜兩週運程重點（1/2）`
描述加長片 link：`完整兩週運程 → [podcast link]`

## 常見問題

**Q: 某星座分錯段？**
A: 改 `config.yaml` 入面該星座嘅 `names`，加你 SRT 實際用字。

**Q: VTuber 被裁走？**
A: 調 `vtuber_position` 或 `crop_x_offset`。

**Q: 可唔可以直接讀 .prproj？**
A: 而家係用 **export mp4 + srt** 最穩定。`.prproj` 結構複雜，SRT 已經有齊時間軸資訊。
