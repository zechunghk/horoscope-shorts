"""Parse SRT and segment by horoscope sign keywords."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Subtitle:
    index: int
    start_sec: float
    end_sec: float
    text: str


@dataclass
class Segment:
    sign_id: str
    label: str
    start_sec: float
    end_sec: float
    text: str

    @property
    def duration_sec(self) -> float:
        return self.end_sec - self.start_sec


def _time_to_sec(timestamp: str) -> float:
    hours, minutes, rest = timestamp.split(":")
    seconds, millis = rest.split(",")
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000


def parse_srt(path: Path) -> list[Subtitle]:
    content = path.read_text(encoding="utf-8-sig")
    blocks = re.split(r"\n\s*\n", content.strip(), flags=re.MULTILINE)
    subtitles: list[Subtitle] = []

    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 3:
            continue

        index = int(lines[0])
        start_sec, end_sec = (_time_to_sec(part) for part in lines[1].split(" --> "))
        text = " ".join(lines[2:])
        subtitles.append(Subtitle(index, start_sec, end_sec, text))

    return subtitles


def _contains_keyword(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    for keyword in keywords:
        if keyword.lower() in lowered:
            return True
    return False


def segment_by_signs(
    subtitles: list[Subtitle],
    signs_config: list[dict],
    video_duration_sec: float | None = None,
) -> list[Segment]:
    if not subtitles:
        return []

    end_limit = video_duration_sec or subtitles[-1].end_sec
    hits: list[tuple[float, str, str]] = []

    for sign in signs_config:
        if sign.get("is_general"):
            continue
        for subtitle in subtitles:
            if _contains_keyword(subtitle.text, sign["names"]):
                hits.append((subtitle.start_sec, sign["id"], sign["names"][0]))
                break

    hits.sort(key=lambda item: item[0])

    general_cfg = next((s for s in signs_config if s.get("is_general")), None)
    segments: list[Segment] = []

    if general_cfg and hits and hits[0][0] > 0.5:
        general_text = " ".join(
            sub.text for sub in subtitles if sub.end_sec <= hits[0][0]
        )
        segments.append(
            Segment("general", general_cfg["names"][0], 0.0, hits[0][0], general_text)
        )
    elif general_cfg and not hits:
        all_text = " ".join(sub.text for sub in subtitles)
        segments.append(
            Segment("general", general_cfg["names"][0], 0.0, end_limit, all_text)
        )
        return segments

    for index, (start_sec, sign_id, label) in enumerate(hits):
        next_start = hits[index + 1][0] if index + 1 < len(hits) else end_limit
        chunk = [sub for sub in subtitles if sub.start_sec >= start_sec and sub.start_sec < next_start]
        text = " ".join(sub.text for sub in chunk)
        segments.append(Segment(sign_id, label, start_sec, next_start, text))

    return segments


def sec_to_srt_timestamp(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def write_segment_srt(segment: Segment, subtitles: list[Subtitle], output_path: Path) -> None:
    lines: list[str] = []
    counter = 1
    for sub in subtitles:
        if sub.end_sec <= segment.start_sec or sub.start_sec >= segment.end_sec:
            continue
        start = max(sub.start_sec, segment.start_sec) - segment.start_sec
        end = min(sub.end_sec, segment.end_sec) - segment.start_sec
        lines.append(str(counter))
        lines.append(f"{sec_to_srt_timestamp(start)} --> {sec_to_srt_timestamp(end)}")
        lines.append(sub.text)
        lines.append("")
        counter += 1

    output_path.write_text("\n".join(lines), encoding="utf-8")
