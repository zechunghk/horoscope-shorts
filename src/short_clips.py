"""Split long horoscope segments into Short-friendly clips."""

from __future__ import annotations

from dataclasses import dataclass

from srt_parser import Segment, Subtitle


@dataclass
class ShortClip:
    sign_id: str
    label: str
    part: int
    total_parts: int
    start_sec: float
    end_sec: float
    hook_text: str

    @property
    def duration_sec(self) -> float:
        return self.end_sec - self.start_sec

    @property
    def filename_stem(self) -> str:
        part_suffix = f"_part{self.part}" if self.total_parts > 1 else ""
        return f"{self.sign_id}{part_suffix}"


def _pick_hook_text(subtitles: list[Subtitle], start_sec: float, end_sec: float) -> str:
    for sub in subtitles:
        if sub.start_sec >= start_sec and sub.end_sec <= end_sec + 0.01:
            text = sub.text.strip()
            if text:
                return text[:80]
    return ""


def split_segment_to_shorts(
    segment: Segment,
    subtitles: list[Subtitle],
    min_duration: float,
    max_duration: float,
    target_duration: float,
) -> list[ShortClip]:
    duration = segment.duration_sec
    if duration <= max_duration:
        return [
            ShortClip(
                sign_id=segment.sign_id,
                label=segment.label,
                part=1,
                total_parts=1,
                start_sec=segment.start_sec,
                end_sec=segment.end_sec,
                hook_text=_pick_hook_text(subtitles, segment.start_sec, segment.end_sec),
            )
        ]

    segment_subs = [
        sub
        for sub in subtitles
        if sub.end_sec > segment.start_sec and sub.start_sec < segment.end_sec
    ]

    clips: list[ShortClip] = []
    clip_start = segment.start_sec
    estimated_parts = max(2, int(round(duration / target_duration)))

    while clip_start < segment.end_sec - 1:
        remaining = segment.end_sec - clip_start
        if remaining <= max_duration:
            clip_end = segment.end_sec
        else:
            target_end = clip_start + target_duration
            candidates = [
                sub.end_sec
                for sub in segment_subs
                if clip_start + min_duration <= sub.end_sec <= clip_start + max_duration
            ]
            if candidates:
                clip_end = min(candidates, key=lambda t: abs(t - target_end))
            else:
                clip_end = min(clip_start + max_duration, segment.end_sec)
                if clip_end >= segment.end_sec and clip_start > segment.start_sec:
                    clip_end = min(clip_start + target_duration, segment.end_sec)

        if clip_end - clip_start < min_duration and clips:
            merged_end = segment.end_sec
            if merged_end - clips[-1].start_sec <= max_duration:
                clips[-1] = ShortClip(
                    sign_id=clips[-1].sign_id,
                    label=clips[-1].label,
                    part=clips[-1].part,
                    total_parts=clips[-1].total_parts,
                    start_sec=clips[-1].start_sec,
                    end_sec=merged_end,
                    hook_text=clips[-1].hook_text,
                )
            else:
                clips.append(
                    ShortClip(
                        sign_id=segment.sign_id,
                        label=segment.label,
                        part=len(clips) + 1,
                        total_parts=estimated_parts,
                        start_sec=clip_start,
                        end_sec=segment.end_sec,
                        hook_text=_pick_hook_text(subtitles, clip_start, segment.end_sec),
                    )
                )
            break

        clips.append(
            ShortClip(
                sign_id=segment.sign_id,
                label=segment.label,
                part=len(clips) + 1,
                total_parts=estimated_parts,
                start_sec=clip_start,
                end_sec=clip_end,
                hook_text=_pick_hook_text(subtitles, clip_start, clip_end),
            )
        )
        clip_start = clip_end

    if len(clips) >= 2 and clips[-1].duration_sec < min_duration:
        last = clips[-1]
        prev = clips[-2]
        shift = min_duration - last.duration_sec
        new_split = prev.end_sec - shift
        if new_split - prev.start_sec >= min_duration:
            prev.end_sec = new_split
            last.start_sec = new_split
            last.hook_text = _pick_hook_text(subtitles, new_split, last.end_sec)

    total_parts = len(clips)
    return [
        ShortClip(
            sign_id=clip.sign_id,
            label=clip.label,
            part=index,
            total_parts=total_parts,
            start_sec=clip.start_sec,
            end_sec=clip.end_sec,
            hook_text=clip.hook_text,
        )
        for index, clip in enumerate(clips, start=1)
    ]
