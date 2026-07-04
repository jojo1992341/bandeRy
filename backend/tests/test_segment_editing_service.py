"""
tests/test_segment_editing_service.py

Tests unitaires du service d'édition de la bande rythmo :
recalcul de timing, split/merge, verrouillage, recherche/remplacement.
"""

from __future__ import annotations

import pytest

from app.domain.models import TranscriptWord, RythmoSegment
from app.services.segment_editing_service import SegmentEditingService, SegmentEditingError


def _word(text, start, end):
    return TranscriptWord(text=text, start=start, end=end)


def _segment(words, locked=False):
    seg = RythmoSegment(words=words, locked=locked)
    seg.recompute_bounds()
    return seg


def test_update_words_recomputes_bounds():
    service = SegmentEditingService()
    segment = _segment([_word("a", 0.0, 0.5)])

    new_words = [_word("b", 1.0, 1.4), _word("c", 1.5, 2.0)]
    service.update_words(segment, new_words)

    assert segment.start == 1.0
    assert segment.end == 2.0
    assert all(w.is_edited_manually for w in segment.words)


def test_update_words_raises_on_locked_segment():
    service = SegmentEditingService()
    segment = _segment([_word("a", 0.0, 0.5)], locked=True)

    with pytest.raises(SegmentEditingError):
        service.update_words(segment, [_word("b", 1.0, 1.5)])


def test_shift_segment_moves_all_words():
    service = SegmentEditingService()
    segment = _segment([_word("a", 1.0, 1.5), _word("b", 1.6, 2.0)])

    service.shift_segment(segment, 2.0)

    assert segment.words[0].start == 3.0
    assert segment.words[1].end == 4.0
    assert segment.start == 3.0
    assert segment.end == 4.0


def test_shift_segment_never_goes_negative():
    service = SegmentEditingService()
    segment = _segment([_word("a", 0.2, 0.5)])

    service.shift_segment(segment, -5.0)

    assert segment.words[0].start == 0.0
    assert segment.words[0].end >= 0.0


def test_split_segment():
    service = SegmentEditingService()
    w1, w2, w3 = _word("a", 0.0, 0.3), _word("b", 0.4, 0.7), _word("c", 0.8, 1.1)
    segment = _segment([w1, w2, w3])

    first, second = service.split_segment(segment, w2.id)

    assert [w.text for w in first.words] == ["a"]
    assert [w.text for w in second.words] == ["b", "c"]
    assert second.start == 0.4


def test_split_segment_rejects_first_word():
    service = SegmentEditingService()
    w1, w2 = _word("a", 0.0, 0.3), _word("b", 0.4, 0.7)
    segment = _segment([w1, w2])

    with pytest.raises(SegmentEditingError):
        service.split_segment(segment, w1.id)


def test_merge_segments():
    service = SegmentEditingService()
    seg_a = _segment([_word("a", 0.0, 0.3)])
    seg_b = _segment([_word("b", 0.4, 0.7)])

    merged = service.merge_segments(seg_a, seg_b)

    assert [w.text for w in merged.words] == ["a", "b"]
    assert merged.start == 0.0
    assert merged.end == 0.7


def test_find_and_replace_case_insensitive():
    service = SegmentEditingService()
    segment = _segment([_word("Bonjour", 0.0, 0.3), _word("MONDE", 0.4, 0.7)])

    count = service.find_and_replace([segment], search="monde", replace="terre")

    assert count == 1
    assert segment.words[1].text == "terre"


def test_find_and_replace_skips_locked_segments():
    service = SegmentEditingService()
    segment = _segment([_word("monde", 0.0, 0.3)], locked=True)

    count = service.find_and_replace([segment], search="monde", replace="terre")

    assert count == 0
    assert segment.words[0].text == "monde"
