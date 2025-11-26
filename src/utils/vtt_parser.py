"""Parser for WebVTT (VTT) transcript files from Microsoft Teams."""

import re
from typing import List, Tuple

from src.models.transcript import Transcript, TranscriptEntry


def parse_timestamp(timestamp: str) -> float:
    """Convert VTT timestamp to seconds.

    Args:
        timestamp: Timestamp in format HH:MM:SS.mmm

    Returns:
        Time in seconds as float
    """
    parts = timestamp.split(":")
    if len(parts) == 3:
        hours, minutes, seconds = parts
        total_seconds = float(hours) * 3600 + float(minutes) * 60 + float(seconds)
        return total_seconds
    elif len(parts) == 2:
        minutes, seconds = parts
        total_seconds = float(minutes) * 60 + float(seconds)
        return total_seconds
    else:
        return 0.0


def parse_vtt_content(vtt_content: str, meeting_id: str, transcript_id: str) -> Transcript:
    """Parse VTT content into a Transcript object.

    Args:
        vtt_content: Raw VTT file content
        meeting_id: ID of the associated meeting
        transcript_id: ID of the transcript

    Returns:
        Parsed Transcript object
    """
    entries: List[TranscriptEntry] = []
    speakers: set[str] = set()

    # Split content into blocks
    blocks = vtt_content.strip().split("\n\n")

    for block in blocks:
        # Skip header and empty blocks
        if block.startswith("WEBVTT") or not block.strip():
            continue

        lines = block.strip().split("\n")

        # Find timestamp line (format: 00:00:00.000 --> 00:00:05.500)
        timestamp_line = None
        text_lines = []

        for line in lines:
            if "-->" in line:
                timestamp_line = line
            elif line.strip() and not line[0].isdigit():
                # This is a text line
                text_lines.append(line)

        if not timestamp_line or not text_lines:
            continue

        # Parse timestamps
        timestamp_match = re.search(r"([\d:\.]+)\s*-->\s*([\d:\.]+)", timestamp_line)
        if not timestamp_match:
            continue

        start_time = timestamp_match.group(1)
        end_time = timestamp_match.group(2)
        start_seconds = parse_timestamp(start_time)
        end_seconds = parse_timestamp(end_time)

        # Parse speaker and text from lines like: <v Juan García>Text here</v>
        for text_line in text_lines:
            speaker_match = re.search(r"<v\s+([^>]+)>([^<]*)</v>", text_line)
            if speaker_match:
                speaker = speaker_match.group(1).strip()
                text = speaker_match.group(2).strip()
            else:
                # No speaker tag, use generic speaker
                speaker = "Unknown Speaker"
                text = text_line.strip()

            if text:
                speakers.add(speaker)
                entry = TranscriptEntry(
                    speaker=speaker,
                    text=text,
                    start_time=start_time,
                    end_time=end_time,
                    start_seconds=start_seconds,
                    end_seconds=end_seconds,
                )
                entries.append(entry)

    # Calculate duration
    duration = entries[-1].end_seconds if entries else 0.0

    transcript = Transcript(
        id=transcript_id,
        meeting_id=meeting_id,
        content_type="text/vtt",
        entries=entries,
        speakers=sorted(list(speakers)),
        duration_seconds=duration,
        raw_content=vtt_content,
    )

    return transcript


def merge_consecutive_entries(entries: List[TranscriptEntry], max_gap_seconds: float = 2.0) -> List[TranscriptEntry]:
    """Merge consecutive entries from the same speaker with small gaps.

    This helps create more coherent text blocks for LLM processing.

    Args:
        entries: List of transcript entries
        max_gap_seconds: Maximum gap between entries to merge

    Returns:
        List of merged transcript entries
    """
    if not entries:
        return []

    merged: List[TranscriptEntry] = []
    current_entry = entries[0]

    for next_entry in entries[1:]:
        # Check if same speaker and small time gap
        if (current_entry.speaker == next_entry.speaker and
            next_entry.start_seconds - current_entry.end_seconds <= max_gap_seconds):
            # Merge entries
            current_entry = TranscriptEntry(
                speaker=current_entry.speaker,
                text=f"{current_entry.text} {next_entry.text}",
                start_time=current_entry.start_time,
                end_time=next_entry.end_time,
                start_seconds=current_entry.start_seconds,
                end_seconds=next_entry.end_seconds,
            )
        else:
            # Save current and start new
            merged.append(current_entry)
            current_entry = next_entry

    # Add last entry
    merged.append(current_entry)

    return merged
