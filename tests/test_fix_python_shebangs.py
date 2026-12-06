import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.fix_python_shebangs import fix_python_shebangs


class PythonShebangTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.prefix = self.root / "analysis3-26.12"
        self.bin = self.prefix / "bin"
        self.bin.mkdir(parents=True)
        self.old_prefix = "/jobfs/185906922.gadi-pbs/squashfs-root/opt/conda/analysis3-26.12"

    def script(self, name, content):
        path = self.bin / name
        path.write_bytes(content)
        path.chmod(0o755)
        return path

    def test_repairs_reported_commands_and_older_build_paths(self):
        names = [
            "mkfigs-run", "mkfigs-pushit", "mkfigs-restore", "mkfigs-preview",
            "mkfigs-preview-branch", "LavaVu", "esgdrs", "esgmapfile",
            "esmvaltool", "esgvoc", "build-esm-datastore",
        ]
        body = b"# coding: utf-8\nprint('hello')\n"
        for index, name in enumerate(names):
            prefix = self.old_prefix.replace("185906922", str(index))
            self.script(name, f"#!{prefix}/bin/python\n".encode() + body)

        self.assertEqual(len(fix_python_shebangs(self.prefix)), len(names))
        for name in names:
            self.assertEqual(
                (self.bin / name).read_bytes(),
                f"#!{self.prefix}/bin/python\n".encode() + body,
            )
            self.assertEqual((self.bin / name).stat().st_mode & 0o777, 0o755)
        self.assertEqual(fix_python_shebangs(self.prefix), [])

    def test_preserves_python_version_options_and_body(self):
        body = f"print({self.old_prefix!r})\n".encode()
        path = self.script(
            "versioned", f"#!{self.old_prefix}/bin/python3.12 -s\n".encode() + body
        )
        fix_python_shebangs(self.prefix)
        self.assertEqual(path.read_bytes(), f"#!{self.prefix}/bin/python3.12 -s\n".encode() + body)

    def test_leaves_unrelated_files_and_symlinks_unchanged(self):
        contents = {
            "binary": b"\x7fELF\0\xff" + self.old_prefix.encode(),
            "shell": b"#!/bin/bash\npython script.py\n",
            "env-python": b"#!/usr/bin/env python3\nprint('hello')\n",
            "correct": f"#!{self.prefix}/bin/python\n".encode(),
            "other-environment": f"#!{self.old_prefix.replace('26.12', '26.11')}/bin/python\n".encode(),
            "not-python": f"#!{self.old_prefix}/bin/python-config\n".encode(),
            "shell-argument": f"#!/bin/bash {self.old_prefix}/bin/python\n".encode(),
        }
        for name, content in contents.items():
            self.script(name, content)
        external = self.root / "external"
        external.write_bytes(f"#!{self.old_prefix}/bin/python\n".encode())
        (self.bin / "external-link").symlink_to(external)
        (self.bin / "broken-link").symlink_to(self.root / "missing")
        (self.bin / "directory").mkdir()
        self.assertEqual(fix_python_shebangs(self.prefix), [])
        for name, content in contents.items():
            self.assertEqual((self.bin / name).read_bytes(), content)
        self.assertEqual(external.read_bytes(), f"#!{self.old_prefix}/bin/python\n".encode())

    def test_uses_logical_prefix_and_repaired_command_executes(self):
        (self.bin / "python").symlink_to(sys.executable)
        stable = self.root / "envs" / self.prefix.name
        stable.parent.mkdir()
        stable.symlink_to(self.prefix, target_is_directory=True)
        command = self.script(
            "mkfigs-run", f"#!{self.old_prefix}/bin/python\nprint('launcher works')\n".encode()
        )
        with self.assertRaises(FileNotFoundError):
            subprocess.run([str(command)], check=True, capture_output=True)
        fix_python_shebangs(stable)
        self.assertTrue(command.read_bytes().startswith(f"#!{stable}/bin/python\n".encode()))
        result = subprocess.run([str(command)], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout, "launcher works\n")

    def test_repairs_pip_shell_wrapper_and_preserves_hard_links(self):
        (self.bin / "python3").symlink_to(sys.executable)
        path = self.script(
            "long-prefix",
            (f"#!/bin/sh\n'''exec' {self.old_prefix}/bin/python3 -s \"$0\" \"$@\"\n"
             "' '''\nimport sys\nprint(sys.argv[1])\n").encode(),
        )
        alias = self.bin / "alias"
        os.link(path, alias)
        self.assertEqual(len(fix_python_shebangs(self.prefix)), 1)
        self.assertEqual(path.stat().st_ino, alias.stat().st_ino)
        self.assertNotIn(self.old_prefix.encode(), path.read_bytes())
        result = subprocess.run([str(path), "wrapper works"], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout, "wrapper works\n")

    def test_cli_records_repairs_and_clears_stale_marker(self):
        command = self.script("mkfigs-run", f"#!{self.old_prefix}/bin/python\n".encode())
        marker = self.root / "shebangs-changed"
        helper = Path(__file__).resolve().parents[1] / "scripts" / "fix_python_shebangs.py"
        arguments = [sys.executable, str(helper), str(self.prefix), "--changed-file", str(marker)]
        subprocess.run(arguments, check=True, capture_output=True)
        self.assertIn(str(command), marker.read_text())
        subprocess.run(arguments, check=True, capture_output=True)
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
