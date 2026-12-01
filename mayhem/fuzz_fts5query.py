#!/usr/bin/env python3
"""Atheris harness: apsw.fts5query.parse_query_string (FTS5 MATCH syntax parser), then
to_query_string and the to_dict / from_dict round trip (must be lossless) on every query
that parses."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw.fts5query as Q


def TestOneInput(data: bytes):
    s = atheris.FuzzedDataProvider(data).ConsumeUnicodeNoSurrogates(len(data))
    try:
        q = Q.parse_query_string(s)
    except Q.ParseError:
        return
    Q.to_query_string(q)
    d = Q.to_dict(q)
    q2 = Q.from_dict(d)
    if Q.to_dict(q2) != d:
        raise AssertionError("to_dict/from_dict round trip changed the query")


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
