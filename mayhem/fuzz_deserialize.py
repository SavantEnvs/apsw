#!/usr/bin/env python3
"""Atheris harness: a database image loaded with Connection.deserialize, then queried
(integrity_check, schema, each table bounded by a VM step budget), described by
apsw.ext.dbinfo, and serialized back."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw
    import apsw.ext


def TestOneInput(data: bytes):
    con = apsw.Connection(":memory:")
    try:
        con.limit(apsw.SQLITE_LIMIT_LENGTH, 1 << 20)
        con.set_progress_handler(lambda: True, 200000)
        try:
            con.deserialize("main", data)
        except apsw.Error:
            return
        try:
            apsw.ext.dbinfo(con)
        except apsw.Error:
            pass
        try:
            con.execute("pragma integrity_check").get
            names = [r[0] for r in con.execute("select name from sqlite_schema where type='table'")]
            for n in names[:16]:
                for _ in con.execute(f'select * from "{n.replace(chr(34), chr(34) * 2)}" limit 50'):
                    pass
        except (apsw.Error, apsw.ExecutionCompleteError, ValueError):
            pass
        try:
            con.serialize("main")
        except apsw.Error:
            pass
    finally:
        con.close()


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
