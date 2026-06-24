"""FFmpeg helpers for 16:9 -> 9:16 Shorts rendering."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("搵唔到 ffmpeg，請先安裝：https://ffmpeg.org/download.html")
    return ffmpeg


def probe_duration(video_path: Path) -> float:
    ffmpeg = require_ffmpeg()
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-i",
        str(video_path),
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    for line in result.stderr.splitlines():
        if "Duration:" in line:
            time_part = line.split("Duration:")[1].split(",")[0].strip()
            hours, minutes, seconds = time_part.split(":")
            return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    raise RuntimeError(f"讀唔到影片長度：{video_path}")


def crop_x_for_position(position: str, source_width: int = 1920, source_height: int = 1080) -> int:
    crop_width = int(round(source_height * 9 / 16))
    if position == "left":
        return 0
    if position == "right":
        return source_width - crop_width
    return int((source_width - crop_width) / 2)


def build_ffmpeg_command(
    input_video: Path,
    output_video: Path,
    start_sec: float,
    end_sec: float,
    srt_path: Path | None,
    config: dict,
) -> list[str]:
    ffmpeg = require_ffmpeg()
    duration = max(0.1, end_sec - start_sec)
    crop_width = int(round(1080 * 9 / 16))
    crop_x = config.get("crop_x_offset")
    if crop_x is None:
        crop_x = crop_x_for_position(config.get("vtuber_position", "center"))

    vf_parts = [f"crop={crop_width}:1080:{crop_x}:0", "scale=1080:1920"]
    if config.get("subtitles", {}).get("burn_in", True) and srt_path:
        escaped = str(srt_path).replace("\\", "/").replace(":", "\\:")
        font_size = config.get("subtitles", {}).get("font_size", 22)
        margin_bottom = config.get("subtitles", {}).get("margin_bottom", 120)
        vf_parts.append(
            f"subtitles='{escaped}':force_style='FontSize={font_size},MarginV={margin_bottom},Outline=2,Shadow=1'"
        )

    output_cfg = config.get("output", {})
    cmd = [
        ffmpeg,
        "-y",
        "-ss",
        f"{start_sec:.3f}",
        "-i",
        str(input_video),
        "-t",
        f"{duration:.3f}",
        "-vf",
        ",".join(vf_parts),
        "-c:v",
        output_cfg.get("video_codec", "libx264"),
        "-crf",
        str(output_cfg.get("crf", 23)),
        "-c:a",
        output_cfg.get("audio_codec", "aac"),
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_video),
    ]
    return cmd


def run_ffmpeg(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-2000:] or "FFmpeg 失敗")


def write_premiere_markers(clips: list, output_csv: Path) -> None:
  """Export CSV markers for manual import into Premiere."""
  lines = ["Name,Start,Duration,Comment"]
  for clip in clips:
      name = f"SHORT_{clip.sign_id}_{clip.part:02d}"
      comment = clip.hook_text.replace(",", " ")
      lines.append(f"{name},{clip.start_sec:.3f},{clip.duration_sec:.3f},{comment}")
  output_csv.write_text("\n".join(lines), encoding="utf-8")


def write_manifest(clips: list, output_json: Path) -> None:
    payload = [
        {
            "sign_id": clip.sign_id,
            "label": clip.label,
            "part": clip.part,
            "total_parts": clip.total_parts,
            "start_sec": round(clip.start_sec, 3),
            "end_sec": round(clip.end_sec, 3),
            "duration_sec": round(clip.duration_sec, 3),
            "hook_text": clip.hook_text,
            "filename": f"{clip.filename_stem}.mp4",
        }
        for clip in clips
    ]
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
