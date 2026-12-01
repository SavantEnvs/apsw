#!/usr/bin/env python3
"""Atheris harness: apsw.shell.Shell (what `python -m apsw` runs) fed a script of SQL and
dot-commands on stdin, against a fresh in-memory database per input; output goes to StringIO.

Dot-commands are ALLOW-LISTED (checked on the parsed command name, after the shell's own
shlex split): commands that touch files, the environment or the process (.open, .read,
.output, .import, .autoimport, .backup, .restore, .load, .log, .cd, .shell, .py, .exit,
.quit, .bail, .connection, .close, .encoding, .timeout, .vfs*) are rejected with the shell's
own Error, so every input's result depends only on that input. ATTACH is denied by the
authorizer; inputs containing the keyword VACUUM (VACUUM INTO writes a file) are rejected up
front, sound because an SQL keyword cannot be spelled any other way."""
import io
import shlex
import sys
import atheris

with atheris.instrument_imports():
    import apsw
    import apsw.shell

ALLOWED = {
    "changes", "colour", "databases", "dbconfig", "dbinfo", "dump", "echo", "exceptions",
    "find", "ftsq", "header", "help", "indices", "limit", "mode", "nullvalue", "pages",
    "parameter", "print", "prompt", "schema", "separator", "show", "tables", "timer",
    "version", "width",
}
SQLITE_ATTACH = 24


class FuzzShell(apsw.shell.Shell):
    def process_command(self, command):
        try:
            name = shlex.split(command)[0][1:].replace("-", "_")
        except (ValueError, IndexError):
            name = ""
        if name not in ALLOWED:
            raise self.Error(f"command not allowed in fuzzing: {name!r}")
        return super().process_command(command)


def TestOneInput(data: bytes):
    # PRAGMA soft/hard_heap_limit set process-global limits that outlive the
    # per-input connection; reset them so every input runs from the same state.
    apsw.soft_heap_limit(0)
    apsw.hard_heap_limit(0)
    script = data.decode("utf-8", "replace")
    if "vacuum" in script.lower():
        return -1
    con = apsw.Connection(":memory:")
    try:
        con.authorizer = lambda op, *a: apsw.SQLITE_DENY if op == SQLITE_ATTACH else apsw.SQLITE_OK
        con.set_progress_handler(lambda: True, 200000)
        con.limit(apsw.SQLITE_LIMIT_LENGTH, 1 << 20)
        out, err = io.StringIO(), io.StringIO()
        shell = FuzzShell(stdin=io.StringIO(script), stdout=out, stderr=err, db=con)
        try:
            shell.cmdloop()
        except SystemExit:
            pass
    finally:
        con.close()


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
