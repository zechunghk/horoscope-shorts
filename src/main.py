#!/usr/bin/env python3
"""Horoscope podcast -> YouTube Shorts batch pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from render import (
    build_ffmpeg_command,
    probe_duration,
    run_ffmpeg,
    write_manifest,
    write_premiere_markers,
)
from short_clips import split_segment_to_shorts
from srt_parser import Segment, parse_srt, segment_by_signs, write_segment_srt


def load_config(config_path: Path) -> dict:
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def analyze(srt_path: Path, video_path: Path | None, config: dict) -> list:
    subtitles = parse_srt(srt_path)
    duration = probe_duration(video_path) if video_path else subtitles[-1].end_sec
    segments = segment_by_signs(subtitles, config["signs"], duration)

    shorts_cfg = config.get("shorts", {})
    all_clips = []
    for segment in segments:
        all_clips.extend(
            split_segment_to_shorts(
                segment,
                subtitles,
                min_duration=shorts_cfg.get("min_duration_sec", 15),
                max_duration=shorts_cfg.get("max_duration_sec", 60),
                target_duration=shorts_cfg.get("target_duration_sec", 45),
            )
        )
    return all_clips


def cmd_analyze(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    clips = analyze(args.srt, args.video, config)
    output_dir = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    write_manifest(clips, output_dir / "clips.json")
    write_premiere_markers(clips, output_dir / "premiere_markers.csv")

    print(f"[OK] 分析完成：{len(clips)} 條 Shorts")
    for clip in clips:
        print(
            f"  - {clip.label} part {clip.part}/{clip.total_parts} | "
            f"{clip.start_sec:.1f}s -> {clip.end_sec:.1f}s ({clip.duration_sec:.1f}s)"
        )
    print(f"\n輸出：{output_dir / 'clips.json'}")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    subtitles = parse_srt(args.srt)
    clips = analyze(args.srt, args.video, config)

    output_dir = args.output
    output_dir.mkdir(parents=True, exist_ok=True)
    srt_dir = output_dir / "srt"
    srt_dir.mkdir(exist_ok=True)

    if args.only:
        wanted = set(args.only)
        clips = [clip for clip in clips if clip.sign_id in wanted]

    print(f"[..] 開始 render {len(clips)} 條...")
    for index, clip in enumerate(clips, start=1):
        clip_srt = srt_dir / f"{clip.filename_stem}.srt"
        write_segment_srt(
            Segment(
                sign_id=clip.sign_id,
                label=clip.label,
                start_sec=clip.start_sec,
                end_sec=clip.end_sec,
                text="",
            ),
            subtitles,
            clip_srt,
        )

        output_video = output_dir / f"{clip.filename_stem}.mp4"
        cmd = build_ffmpeg_command(
            input_video=args.video,
            output_video=output_video,
            start_sec=clip.start_sec,
            end_sec=clip.end_sec,
            srt_path=clip_srt,
            config=config,
        )
        print(f"[{index}/{len(clips)}] {output_video.name}")
        run_ffmpeg(cmd)

    write_manifest(clips, output_dir / "clips.json")
    print(f"[OK] 完成，輸出喺：{output_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Horoscope podcast Shorts 工具")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))

    sub = parser.add_subparsers(dest="command", required=True)

    analyze_parser = sub.add_parser("analyze", help="只分析 SRT，輸出 clips.json")
    analyze_parser.add_argument("--srt", type=Path, required=True)
    analyze_parser.add_argument("--video", type=Path, help="可選，用嚟讀精準片長")
    analyze_parser.add_argument("--output", type=Path, default=Path("output/analysis"))
    analyze_parser.set_defaults(func=cmd_analyze)

    render_parser = sub.add_parser("render", help="分析 + FFmpeg 輸出 Shorts")
    render_parser.add_argument("--video", type=Path, required=True, help="Premiere export 嘅 16:9 mp4")
    render_parser.add_argument("--srt", type=Path, required=True)
    render_parser.add_argument("--output", type=Path, default=Path("output/shorts"))
    render_parser.add_argument(
        "--only",
        nargs="+",
        help="只 render 指定星座，例如：--only aries leo scorpio",
    )
    render_parser.set_defaults(func=cmd_render)

    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = build_parser()
    args = parser.parse_args()
    if not args.config.exists():
        print(f"[ERR] 搵唔到 config：{args.config}", file=sys.stderr)
        return 1
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
