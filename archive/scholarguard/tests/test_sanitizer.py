"""Unit tests for Layer 1 sanitizer: zero-width chars, control characters, and PDF filtering."""

from scholarguard.quarantine.sanitizer import clean_text_characters, ZERO_WIDTH_CHARS


def test_clean_text_strips_zero_width_chars():
    zw_sample = "Hello" + "".join(ZERO_WIDTH_CHARS) + "World"
    cleaned, count = clean_text_characters(zw_sample)
    assert cleaned == "HelloWorld"
    assert count == len(ZERO_WIDTH_CHARS)


def test_clean_text_strips_control_characters_except_newline_and_tab():
    control_sample = "Line 1\x00\x01\x07\nLine 2\twith tab\x1f"
    cleaned, count = clean_text_characters(control_sample)
    assert cleaned == "Line 1\nLine 2\twith tab"
    assert count == 4


def test_clean_text_preserves_standard_ascii_and_unicode():
    text = "Attention Is All You Need — Vaswani et al. (2017) © ® €"
    cleaned, count = clean_text_characters(text)
    assert cleaned == text
    assert count == 0
