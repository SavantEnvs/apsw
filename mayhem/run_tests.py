#!/usr/bin/env python3
"""Functional oracle: upstream's own unittest suite (apsw.tests) against the normal build,
plus known-answer checks of the APIs the fuzz targets exercise. Prints a summary line
`APSW-TESTS passed=<n> failed=<n> skipped=<n>` that mayhem/test.sh turns into CTRF."""
import sys
import unittest

import apsw
import apsw.fts5query
import apsw.unicode

passed = failed = 0


def kat(name, got, want):
    global passed, failed
    if got == want:
        passed += 1
    else:
        failed += 1
        print(f"KAT FAIL {name}: got {got!r} want {want!r}")


kat("jsonb roundtrip", apsw.jsonb_decode(apsw.jsonb_encode({"a": [1, 2.5, "x", None, True]})),
    {"a": [1, 2.5, "x", None, True]})
kat("jsonb detect", apsw.jsonb_detect(apsw.jsonb_encode("x")), True)
kat("jsonb not detected", apsw.jsonb_detect(b"\x13x"), False)
try:
    apsw.jsonb_decode(b"\xfc" + b"\xff" * 8)
    kat("jsonb huge length rejected", "no error", "ValueError")
except ValueError:
    kat("jsonb huge length rejected", "ValueError", "ValueError")
kat("grapheme_find", apsw.unicode.grapheme_find("hello world", "wor"), 6)
kat("grapheme_find start/end", apsw.unicode.grapheme_find("abcabc", "abc", 1, 6), 3)
kat("grapheme_length", apsw.unicode.grapheme_length("éx"), 2)
kat("casefold", apsw.unicode.casefold("Straße"), "strasse")
kat("fts5query", apsw.fts5query.to_query_string(apsw.fts5query.parse_query_string("hello AND world")),
    "hello world")
con = apsw.Connection(":memory:")
kat("sql", con.execute("select 1+2, upper('abc')").get, (3, "ABC"))

loader = unittest.defaultTestLoader
import apsw.tests.__main__ as tm  # noqa: E402

suite = unittest.TestSuite()
suite.addTests(loader.loadTestsFromTestCase(tm.APSW))
for mod in ("apsw.tests.jsonb", "apsw.tests.sessiontests", "apsw.tests.ftstests", "apsw.tests.carray"):
    try:
        suite.addTests(loader.loadTestsFromName(mod))
    except Exception as e:  # module absent in this version
        print(f"skip {mod}: {e}")
res = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(suite)
bad = len(res.failures) + len(res.errors) + len(res.unexpectedSuccesses)
skipped = len(res.skipped)
ok = res.testsRun - bad - skipped
print(f"APSW-TESTS passed={ok + passed} failed={bad + failed} skipped={skipped}")
sys.exit(1 if bad + failed else 0)
