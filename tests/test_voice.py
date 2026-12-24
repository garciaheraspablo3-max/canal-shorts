import pytest

from packages.core.voice.align import align_words


def test_words_anchor_to_the_pause_after_punctuation():
    words = ["Hello", "there.", "General", "news"]
    timings = align_words(words, [5, 5, 5, 5], (0.0, 4.0), [(1.5, 2.3)])
    assert [t.word for t in timings] == words
    assert timings[1].end == pytest.approx(1.5)
    assert timings[2].start == pytest.approx(2.3)
    assert timings[-1].end == pytest.approx(4.0)


def test_far_pauses_are_ignored():
    timings = align_words(["One,", "two"], [1, 1], (0.0, 4.0), [(3.8, 3.9)])
    assert timings[0].end == pytest.approx(2.0)
