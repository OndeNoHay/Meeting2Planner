"""Tests for VTT parser functionality."""

import pytest

from src.utils.vtt_parser import parse_vtt_content, parse_timestamp, merge_consecutive_entries
from src.models.transcript import TranscriptEntry


def test_parse_timestamp():
    """Test timestamp parsing to seconds."""
    assert parse_timestamp("00:00:00.000") == 0.0
    assert parse_timestamp("00:00:05.500") == 5.5
    assert parse_timestamp("00:01:30.250") == 90.25
    assert parse_timestamp("01:00:00.000") == 3600.0


def test_parse_vtt_content_basic():
    """Test basic VTT content parsing."""
    vtt_content = """WEBVTT

00:00:00.000 --> 00:00:05.500
<v Juan García>Bueno, empezamos la reunión de seguimiento del proyecto.</v>

00:00:05.500 --> 00:00:12.300
<v María López>Sí, tengo pendiente revisar los requisitos del cliente.</v>
"""

    transcript = parse_vtt_content(vtt_content, "meeting-123", "transcript-456")

    assert transcript.id == "transcript-456"
    assert transcript.meeting_id == "meeting-123"
    assert len(transcript.entries) == 2
    assert len(transcript.speakers) == 2
    assert "Juan García" in transcript.speakers
    assert "María López" in transcript.speakers

    # Check first entry
    entry1 = transcript.entries[0]
    assert entry1.speaker == "Juan García"
    assert "empezamos la reunión" in entry1.text
    assert entry1.start_seconds == 0.0
    assert entry1.end_seconds == 5.5


def test_parse_vtt_content_no_speakers():
    """Test VTT content without speaker tags."""
    vtt_content = """WEBVTT

00:00:00.000 --> 00:00:05.000
Some text without speaker tag
"""

    transcript = parse_vtt_content(vtt_content, "meeting-123", "transcript-456")

    assert len(transcript.entries) == 1
    assert transcript.entries[0].speaker == "Unknown Speaker"


def test_merge_consecutive_entries():
    """Test merging consecutive entries from same speaker."""
    entries = [
        TranscriptEntry(
            speaker="Juan García",
            text="Primera parte",
            start_time="00:00:00.000",
            end_time="00:00:03.000",
            start_seconds=0.0,
            end_seconds=3.0,
        ),
        TranscriptEntry(
            speaker="Juan García",
            text="Segunda parte",
            start_time="00:00:03.500",
            end_time="00:00:06.000",
            start_seconds=3.5,
            end_seconds=6.0,
        ),
        TranscriptEntry(
            speaker="María López",
            text="Otra persona",
            start_time="00:00:07.000",
            end_time="00:00:10.000",
            start_seconds=7.0,
            end_seconds=10.0,
        ),
    ]

    merged = merge_consecutive_entries(entries, max_gap_seconds=2.0)

    assert len(merged) == 2
    assert merged[0].speaker == "Juan García"
    assert "Primera parte Segunda parte" in merged[0].text
    assert merged[1].speaker == "María López"


def test_transcript_get_formatted_text():
    """Test formatted text generation."""
    vtt_content = """WEBVTT

00:00:00.000 --> 00:00:05.000
<v Juan García>Hola</v>

00:00:05.000 --> 00:00:10.000
<v María López>Mundo</v>
"""

    transcript = parse_vtt_content(vtt_content, "meeting-123", "transcript-456")
    formatted = transcript.get_formatted_text()

    assert "Juan García: Hola" in formatted
    assert "María López: Mundo" in formatted


def test_transcript_get_plain_text():
    """Test plain text generation."""
    vtt_content = """WEBVTT

00:00:00.000 --> 00:00:05.000
<v Juan García>Hola</v>

00:00:05.000 --> 00:00:10.000
<v María López>Mundo</v>
"""

    transcript = parse_vtt_content(vtt_content, "meeting-123", "transcript-456")
    plain = transcript.get_plain_text()

    assert "Hola Mundo" in plain
    assert ":" not in plain  # No speaker markers
