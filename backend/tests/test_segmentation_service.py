"""
tests/test_segmentation_service.py

Tests unitaires du service de segmentation.
Ne nécessite ni GPU ni modèle ML : logique pure sur des TranscriptWord.
"""

from __future__ import annotations

from app.domain.models import TranscriptWord
from app.services.segmentation_service import SegmentationService, SegmentationConfig


def _make_word(text: str, start: float, end: float) -> TranscriptWord:
    return TranscriptWord(text=text, start=start, end=end)


def test_segment_breaks_on_silence_gap():
    words = [
        _make_word("Bonjour", 0.0, 0.4),
        _make_word("tout", 0.45, 0.6),
        _make_word("le", 0.62, 0.7),
        _make_word("monde", 0.72, 1.1),
        _make_word("Comment", 2.6, 3.0),  # gap de 1.5s
        _make_word("allez-vous", 3.05, 3.6),
    ]
    service = SegmentationService(SegmentationConfig(max_silence_gap=0.6))
    segments = service.segment(words)

    assert len(segments) == 2
    assert [w.text for w in segments[0].words] == ["Bonjour", "tout", "le", "monde"]
    assert [w.text for w in segments[1].words] == ["Comment", "allez-vous"]


def test_segment_breaks_on_max_words():
    words = [_make_word(f"mot{i}", i * 0.3, i * 0.3 + 0.2) for i in range(10)]
    service = SegmentationService(SegmentationConfig(max_words_per_segment=4, max_silence_gap=999))
    segments = service.segment(words)

    assert all(len(seg.words) <= 4 for seg in segments)
    assert sum(len(seg.words) for seg in segments) == 10


def test_segment_bounds_are_recomputed():
    words = [
        _make_word("a", 1.0, 1.2),
        _make_word("b", 1.3, 1.8),
    ]
    service = SegmentationService()
    segments = service.segment(words)

    assert len(segments) == 1
    assert segments[0].start == 1.0
    assert segments[0].end == 1.8


def test_empty_words_returns_empty_list():
    service = SegmentationService()
    assert service.segment([]) == []
