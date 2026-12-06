#!/usr/bin/env python3
"""Relocate Python entry points written into the temporary SquashFS tree."""

import argparse
import os
import re
from pathlib import Path


def fix_python_shebangs(prefix):
    """Repair this environment's build-time interpreter paths in bin/."""
    # Do not resolve the prefix: during a build it is a symlink into jobfs.
    prefix = os.fsencode(os.fspath(prefix).rstrip("/"))
    environment = re.escape(prefix.rsplit(b"/", 1)[-1])
    interpreter = re.compile(
        rb"(?P<start>^#![ \t]*|^'''exec' [\"']?)"
        rb"/[^ \t\r\n\"']*/squashfs-root/opt/conda/" + environment
        + rb"/bin/(?P<python>python(?:[0-9]+(?:\.[0-9]+)*)?)(?=[ \t\r\n\"']|$)",
        re.MULTILINE,
    )
    changed = []
    for script in sorted((Path(os.fsdecode(prefix)) / "bin").iterdir()):
        # External executables and symlink targets must not be modified.
        if script.is_symlink() or not script.is_file():
            continue
        with script.open("rb") as stream:
            if stream.read(2) != b"#!":
                continue
            stream.seek(0)
            header = stream.readline()
            if header == b"#!/bin/sh\n":
                # pip uses this shell/Python wrapper for long interpreter paths.
                second = stream.readline()
                third = stream.readline()
                if not (second.startswith(b"'''exec' ") and third == b"' '''\n"):
                    continue
                header += second + third
            fixed = interpreter.sub(
                lambda match: match["start"] + prefix + b"/bin/" + match["python"],
                header, count=1,
            )
            if fixed == header:
                continue
            body = stream.read()
        # Updating in place preserves executable permissions and hard links.
        script.write_bytes(fixed + body)
        changed.append(script)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", help="Stable environment prefix (do not resolve symlinks)")
    parser.add_argument("--changed-file", type=Path, help="Record repairs for the build pipeline")
    args = parser.parse_args()
    changed = fix_python_shebangs(args.prefix)
    for script in changed:
        print(f"Repaired Python interpreter: {script}")
    if args.changed_file:
        if changed:
            args.changed_file.write_text("\n".join(str(script) for script in changed) + "\n")
        else:
            args.changed_file.unlink(missing_ok=True)
    print(f"Repaired {len(changed)} Python entry points")


if __name__ == "__main__":
    main()
