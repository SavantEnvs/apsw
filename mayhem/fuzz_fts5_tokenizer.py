#!/usr/bin/env python3
"""Atheris harness: FTS5 tokenizers through Connection.fts5_tokenizer (src/fts.c bridge, the
UTF-8 offset mappers in src/unicode.c, apsw.fts5's html/json/simplify/ngram/unicodewords
tokenizers and SQLite's own unicode61/porter/trigram). The first byte picks the tokenizer
chain and flags; the rest is the UTF-8 document."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw
    import apsw.fts5

CHAINS = [
    ["unicodewords"],
    ["simplify", "casefold", "true", "strip", "true", "unicodewords"],
    ["html", "unicodewords"],
    ["html", "simplify", "casefold", "true", "unicodewords"],
    ["json", "unicodewords"],
    ["json", "include_keys", "1", "simplify", "strip", "true", "unicodewords"],
    ["ngram", "ngrams", "1-4"],
    ["html", "ngram", "ngrams", "3"],
    ["unicode61", "remove_diacritics", "2"],
    ["porter", "unicode61"],
    ["trigram", "case_sensitive", "0"],
    ["html", "trigram"],
]

con = apsw.Connection(":memory:")
apsw.fts5.register_tokenizers(con, apsw.fts5.map_tokenizers)
TOKS = [con.fts5_tokenizer(c[0], c[1:]) for c in CHAINS]


def TestOneInput(data: bytes):
    if len(data) < 2:
        return
    ctl = data[0]
    doc = data[1:]
    tok = TOKS[ctl % len(TOKS)]
    flags = (apsw.FTS5_TOKENIZE_DOCUMENT, apsw.FTS5_TOKENIZE_QUERY,
             apsw.FTS5_TOKENIZE_QUERY | apsw.FTS5_TOKENIZE_PREFIX, apsw.FTS5_TOKENIZE_AUX)[(ctl >> 4) & 3]
    try:
        res = tok(doc, flags, None, include_offsets=bool(ctl & 0x40), include_colocated=bool(ctl & 0x80))
    except (apsw.Error, ValueError, UnicodeDecodeError):
        return
    if ctl & 0x40:
        for t in res:
            s, e = t[0], t[1]
            if not (0 <= s <= e <= len(doc)):
                raise AssertionError(f"token offsets {s},{e} outside document of {len(doc)} bytes")


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
