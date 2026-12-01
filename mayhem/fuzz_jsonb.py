#!/usr/bin/env python3
"""Atheris harness: apsw.jsonb_detect / jsonb_decode (src/jsonb.c) on raw bytes.

The first byte selects decode options (hooks, parse_int/parse_float); the rest is the JSONB
blob. A successfully decoded value is re-encoded with jsonb_encode (the encoder in the same
file) and must decode back to an equal value when it contains no NaN."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw


def _hook(x, *rest):
    return x


def TestOneInput(data: bytes):
    if not data:
        return
    flags, blob = data[0], data[1:]
    kw = {}
    if flags & 1:
        kw["object_hook"] = _hook
    elif flags & 2:
        kw["object_pairs_hook"] = _hook
    if flags & 4:
        kw["array_hook"] = _hook
    if flags & 8:
        kw["parse_int"] = _hook
    if flags & 16:
        kw["parse_float"] = _hook
    apsw.jsonb_detect(blob)
    try:
        value = apsw.jsonb_decode(blob, **kw)
    except (ValueError, RecursionError):
        return
    if kw:
        return
    try:
        enc = apsw.jsonb_encode(value)
    except (ValueError, TypeError, RecursionError):
        return
    if not apsw.jsonb_detect(enc):
        raise AssertionError("jsonb_encode output not detected as JSONB")
    again = apsw.jsonb_decode(enc)
    if repr(again) != repr(value) and "nan" not in repr(value):
        raise AssertionError(f"round trip mismatch {value!r} != {again!r}")


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
