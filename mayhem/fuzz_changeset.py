#!/usr/bin/env python3
"""Atheris harness: apsw session changesets (src/session.c + SQLite's changeset parser).

The input (after one control byte) is a changeset blob: it is iterated (every TableChange
field read), inverted, concatenated with itself, fed to a ChangesetBuilder and applied to a
fresh in-memory database whose conflict handler returns a control-byte-chosen action."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw

SCHEMA = """
create table t1(a integer primary key, b, c);
create table t2(x text, y, z, primary key(x, y));
insert into t1 values(1, 'one', 1.5), (2, x'0102', null);
insert into t2 values('k', 1, 'v');
"""


def read(tc):
    return (tc.name, tc.op, tc.opcode, tc.old, tc.new, tc.pk_columns, tc.column_count,
            tc.indirect, tc.fk_conflicts)


def TestOneInput(data: bytes):
    if not data:
        return
    ctl, cs = data[0], data[1:]
    try:
        for tc in apsw.Changeset.iter(cs):
            read(tc)
    except (apsw.Error, UnicodeDecodeError):
        pass
    try:
        inv = apsw.Changeset.invert(cs)
        for tc in apsw.Changeset.iter(inv):
            read(tc)
    except (apsw.Error, UnicodeDecodeError):
        pass
    try:
        apsw.Changeset.concat(cs, cs)
    except (apsw.Error, UnicodeDecodeError):
        pass
    try:
        b = apsw.ChangesetBuilder()
        b.add(cs)
        b.output()
    except (apsw.Error, UnicodeDecodeError):
        pass
    con = apsw.Connection(":memory:")
    try:
        con.execute(SCHEMA)

        def conflict(reason, tc):
            read(tc)
            tc.conflict
            return ctl % 3  # OMIT, REPLACE, ABORT

        try:
            apsw.Changeset.apply(cs, con, conflict=conflict, filter_change=lambda tc: bool(read(tc)),
                                 flags=(ctl >> 2) & 3, rebase=bool(ctl & 0x10))
        except (apsw.Error, UnicodeDecodeError):
            pass
    finally:
        con.close()


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
