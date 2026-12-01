#!/usr/bin/env python3
"""Generate the interpreter's existing warning/trap tables from their manuals."""
import json
from pathlib import Path
import re
import sys

kind, source, output = sys.argv[1:]
text = Path(source).read_text()
result = ["/* Generated from " + source + "; do not edit. */"]
if kind == "trap_msg":
    result += ["    " + json.dumps(line[2:]) + "," for line in text.splitlines()]
else:
    entries = re.findall(r'^\.Wn\s+"(.*)"\s+(W\w+)\s+(\d+)\s*$', text, re.M)
    if not entries:
        raise ValueError("warning table is empty")
    if kind == "warn.h":
        result += [f"#define {name} {number}" for _, name, number in entries]
        result += ["void init_wmsg(void);", "void do_warn(int, int, const char *);",
                   "void set_wmask(int);", "#define warning(n) do_warn((n), __LINE__, __FILE__)"]
    elif kind == "warn_msg":
        result += ["    {" + json.dumps(message.replace(r"\-", "-")) + ", " + name + "},"
                   for message, name, _ in entries]
    else:
        raise ValueError("unknown table " + kind)
Path(output).write_text("\n".join(result) + "\n")
