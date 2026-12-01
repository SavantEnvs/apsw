#!/usr/bin/env python3
"""Atheris harness: apsw.unicode (the apsw._unicode C module, src/unicode.c): grapheme_find /
grapheme_substr with arbitrary (incl. extreme) start/end, the grapheme/word/sentence/line break
iterators from an offset, casefold, strip, text_width, codepoint_name."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw.unicode as U

I64 = (-(2**63), 2**63 - 1)
ERRS = (ValueError, OverflowError, IndexError)


def TestOneInput(data: bytes):
    fdp = atheris.FuzzedDataProvider(data)
    start = fdp.ConsumeIntInRange(*I64)
    end = fdp.ConsumeIntInRange(*I64)
    small = fdp.ConsumeIntInRange(-4, 64)
    sub = fdp.ConsumeUnicodeNoSurrogates(fdp.ConsumeIntInRange(0, 8))
    text = fdp.ConsumeUnicodeNoSurrogates(fdp.remaining_bytes())
    for s, e in ((start, end), (small, end), (start, None), (small, small + len(sub))):
        try:
            U.grapheme_find(text, sub, s, e)
        except ERRS:
            pass
        try:
            U.grapheme_substr(text, s, e)
        except ERRS:
            pass
    off = small if small < len(text) + 2 else 0
    for fn in (U.grapheme_iter, U.word_iter, U.sentence_iter, U.line_break_iter,
               U.sentence_iter_with_offsets, U.line_break_iter_with_offsets, U.split_lines):
        try:
            for _ in fn(text, off):
                pass
        except ERRS:
            pass
    try:
        U.grapheme_length(text, off)
        U.text_width(text, off)
        U.text_width_substr(text, max(1, small), off)
    except ERRS:
        pass
    if U.casefold(text) != U.casefold(U.casefold(text)):
        raise AssertionError("casefold not idempotent")
    U.strip(text)
    for ch in text[:16]:
        U.codepoint_name(ch)


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
