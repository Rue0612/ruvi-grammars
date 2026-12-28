#!/usr/bin/env python3
"""Checks what `pack-grammars.sh` wrote before anybody can download it.

Usage: check_archives.py DIR URL
  DIR  the directory with the archives and `prebuilt.toml`
  URL  where the archives will be published

It reads the archives and never runs what is in them. The list of allowed
imports shows a parser that suddenly opens files or sockets, or that needs a
newer glibc. It isn't proof that a parser is honest: machine code can call the
kernel without importing anything.
"""

import hashlib
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from pathlib import Path

PLATFORM = "x86_64-linux"
LIST = "prebuilt.toml"
FOLDERS = {"lib", "queries", "licenses"}
PARSER = re.compile(r"lib/[a-z0-9_]+\.so")
OTHER_FILES = re.compile(r"queries/[a-z_-]+\.scm|licenses/[A-Za-z0-9_-][A-Za-z0-9._-]*")
# Without it Ruvi shows the language without colors.
HIGHLIGHTS = "queries/highlights.scm"
LIBRARIES = {"libc.so.6"}
# With the glibc version each one asks for. Ruvi runs with glibc 2.35 or newer.
IMPORTS = {
    # Added by the compiler to every library.
    "_ITM_deregisterTMCloneTable",
    "_ITM_registerTMCloneTable",
    "__cxa_finalize",
    "__cxa_finalize@GLIBC_2.2.5",
    "__gmon_start__",
    "__stack_chk_fail@GLIBC_2.4",
    # Memory and text.
    "__assert_fail@GLIBC_2.2.5",
    "__ctype_b_loc@GLIBC_2.3",
    "abort@GLIBC_2.2.5",
    "calloc@GLIBC_2.2.5",
    "free@GLIBC_2.2.5",
    "iswalnum@GLIBC_2.2.5",
    "iswalpha@GLIBC_2.2.5",
    "iswdigit@GLIBC_2.2.5",
    "iswspace@GLIBC_2.2.5",
    "malloc@GLIBC_2.2.5",
    "memcmp@GLIBC_2.2.5",
    "memcpy@GLIBC_2.14",
    "memset@GLIBC_2.2.5",
    "realloc@GLIBC_2.2.5",
    "strcmp@GLIBC_2.2.5",
    "strlen@GLIBC_2.2.5",
    "strncpy@GLIBC_2.2.5",
    "towlower@GLIBC_2.2.5",
    "towupper@GLIBC_2.2.5",
}


def output(*command):
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def parser_problems(parser):
    """What the compiled parser `parser` asks for and shouldn't."""
    with tempfile.NamedTemporaryFile(suffix=".so") as file:
        file.write(parser)
        file.flush()
        symbols = output("nm", "-D", "--undefined-only", file.name)
        dynamic = output("readelf", "-dW", file.name)
    imports = {line.split()[-1] for line in symbols.splitlines() if line.strip()}
    libraries = set(re.findall(r"\(NEEDED\).*\[(.*)\]", dynamic))
    for name in sorted(imports - IMPORTS):
        yield f"the parser imports {name}"
    for name in sorted(libraries - LIBRARIES):
        yield f"the parser loads {name}"


def archive_problems(path):
    """What is wrong inside the archive `path`."""
    parsers, licenses, seen = [], 0, set()
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            name = member.name
            if name in seen:
                yield f"{name} is there twice"
            seen.add(name)
            if member.isdir() and name in FOLDERS:
                continue
            if member.isreg() and PARSER.fullmatch(name):
                parsers.append(archive.extractfile(member).read())
            elif member.isreg() and OTHER_FILES.fullmatch(name):
                licenses += name.startswith("licenses/")
            else:
                yield f"{name} shouldn't be there"
    if len(parsers) != 1:
        yield f"{len(parsers)} parsers instead of one"
    if HIGHLIGHTS not in seen:
        yield f"no {HIGHLIGHTS}"
    if not licenses:
        yield "no license"
    for parser in parsers:
        yield from parser_problems(parser)


def list_problems(folder, url):
    """Where `prebuilt.toml` and the files next to it differ."""
    listed = {LIST}
    grammars = tomllib.loads((folder / LIST).read_text()).get("grammar", [])
    if not grammars:
        yield "the list is empty"
    for grammar in grammars:
        name = f"{grammar['name']}-{PLATFORM}.tar.gz"
        listed.add(name)
        path = folder / name
        sha256 = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if grammar["download"] != {PLATFORM: {"url": f"{url}/{name}", "sha256": sha256}}:
            yield f"wrong entry for {name}"
    for name in sorted({p.name for p in folder.iterdir()} - listed):
        yield f"{name} isn't in the list"


def problems(folder, url):
    for problem in list_problems(folder, url):
        yield f"{LIST}: {problem}"
    for path in sorted(folder.glob("*.tar.gz")):
        for problem in archive_problems(path):
            yield f"{path.name}: {problem}"


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: check_archives.py DIR URL")
    folder, url = Path(sys.argv[1]), sys.argv[2]
    found = list(problems(folder, url))
    for problem in found:
        print(f"::error::{problem}")
    if found:
        sys.exit(1)
    print(f"{len(list(folder.glob('*.tar.gz')))} archives are right")


if __name__ == "__main__":
    main()
