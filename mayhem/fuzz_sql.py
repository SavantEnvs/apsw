#!/usr/bin/env python3
"""Atheris harness: SQL text through Connection.execute (src/cursor.c, statementcache.c,
connection.c callback trampolines, vtable.c) on a fresh in-memory database with Python
scalar/aggregate/window functions, a collation and an apsw.ext virtual table registered.

Per input state is fresh (new :memory: connection). ATTACH is denied by the authorizer and
VACUUM by the exec tracer so no input can create files in the working directory; a progress
handler bounds each input to a fixed number of VM steps (deterministic, not a timer)."""
import sys
import atheris

with atheris.instrument_imports():
    import apsw
    import apsw.ext

SQLITE_ATTACH = 24


def authorizer(op, p1, p2, db, trigger):
    return apsw.SQLITE_DENY if op == SQLITE_ATTACH else apsw.SQLITE_OK


def exec_tracer(cur, sql, bindings):
    return not sql.lstrip().upper().startswith("VACUUM")


class Agg:
    def __init__(self):
        self.v = []

    def step(self, *args):
        self.v.append(args)

    def final(self):
        return len(self.v)


class Win:
    def __init__(self):
        self.n = 0

    def step(self, *args):
        self.n += 1

    def inverse(self, *args):
        self.n -= 1

    def value(self):
        return self.n

    def final(self):
        return self.n


def table_gen(n: int = 3):
    for i in range(min(int(n) if isinstance(n, int) else 3, 20)):
        yield {"i": i, "s": str(i), "b": bytes([i])}


table_gen.columns = ("i", "s", "b")
table_gen.column_access = apsw.ext.VTColumnAccess.By_Name


def TestOneInput(data: bytes):
    # PRAGMA soft/hard_heap_limit set process-global limits that outlive the
    # per-input connection; reset them so every input runs from the same state.
    apsw.soft_heap_limit(0)
    apsw.hard_heap_limit(0)
    fdp = atheris.FuzzedDataProvider(data)
    nbind = fdp.ConsumeIntInRange(0, 4)
    binds = []
    for _ in range(nbind):
        k = fdp.ConsumeIntInRange(0, 4)
        binds.append((None, fdp.ConsumeInt(8), fdp.ConsumeRegularFloat(),
                      fdp.ConsumeUnicodeNoSurrogates(8), fdp.ConsumeBytes(8))[k])
    sql = fdp.ConsumeUnicodeNoSurrogates(fdp.remaining_bytes())
    try:
        apsw.complete(sql)
    except ValueError:  # embedded NUL: documented rejection
        pass
    for b in binds:
        apsw.format_sql_value(b)
    con = apsw.Connection(":memory:")
    try:
        con.limit(apsw.SQLITE_LIMIT_LENGTH, 1 << 20)
        con.limit(apsw.SQLITE_LIMIT_SQL_LENGTH, 1 << 16)
        con.limit(apsw.SQLITE_LIMIT_ATTACHED, 0)
        con.authorizer = authorizer
        con.exec_trace = exec_tracer
        con.set_progress_handler(lambda: True, 100000)
        con.create_scalar_function("pyf", lambda *a: repr(a)[:64])
        con.create_aggregate_function("pyagg", Agg)
        con.create_window_function("pywin", Win)
        con.create_collation("pycoll", lambda a, b: (a > b) - (a < b))
        apsw.ext.make_virtual_module(con, "gen", table_gen)
        con.execute("create table t(a, b text, c blob, d real); insert into t values(1,'x',x'00',2.5)")
        try:
            for row in con.execute(sql, binds if binds else None):
                pass
        except (apsw.Error, apsw.ExecutionCompleteError, apsw.BindingsError, TypeError, ValueError, OverflowError, MemoryError):
            pass
    finally:
        con.close()


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
