"""Tests of `check_archives.py`: python3 -m unittest discover scripts

Needs a C compiler.
"""

import hashlib
import io
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from check_archives import problems

URL = "https://example.com/v1"
FILE = "toy-x86_64-linux.tar.gz"
GOOD = "#include <stdlib.h>\nvoid *tree_sitter_toy(void) { return malloc(1); }"
SOCKET = "#include <sys/socket.h>\nint tree_sitter_toy(void) { return socket(1, 1, 0); }"


def compiled(source, *flags):
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder, "toy.so")
        command = ["cc", "-shared", "-fPIC", "-xc", "-", "-o", str(out), "-Wl,--no-as-needed"]
        subprocess.run([*command, *flags], input=source, text=True, check=True)
        return out.read_bytes()


class CheckArchives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parser = compiled(GOOD)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def files(self, add=None):
        files = {"lib/toy.so": self.parser, "queries/highlights.scm": b"", "licenses/LICENSE": b"MIT"}
        return files | (add or {})

    def found(self, files, link=None, sha256=None):
        path = self.folder / FILE
        with tarfile.open(path, "w:gz") as archive:
            for name, content in files.items():
                member = tarfile.TarInfo(name)
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
            if link:
                member = tarfile.TarInfo(link)
                member.type, member.linkname = tarfile.SYMTYPE, "/etc/passwd"
                archive.addfile(member)
        sha256 = sha256 or hashlib.sha256(path.read_bytes()).hexdigest()
        (self.folder / "prebuilt.toml").write_text(
            f'[[grammar]]\nname = "toy"\n[grammar.download.x86_64-linux]\n'
            f'url = "{URL}/{FILE}"\nsha256 = "{sha256}"\n'
        )
        return list(problems(self.folder, URL))

    def test_a_good_archive_passes(self):
        self.assertEqual(self.found(self.files()), [])

    def test_a_wrong_hash_is_found(self):
        found = self.found(self.files(), sha256="0" * 64)
        self.assertEqual(found, [f"prebuilt.toml: wrong entry for {FILE}"])

    def test_a_file_outside_the_list_is_found(self):
        (self.folder / "extra.tar.gz.sig").write_text("")
        found = self.found(self.files())
        self.assertEqual(found, ["prebuilt.toml: extra.tar.gz.sig isn't in the list"])

    def test_a_new_import_is_found(self):
        found = self.found(self.files(add={"lib/toy.so": compiled(SOCKET)}))
        self.assertEqual(found, [f"{FILE}: the parser imports socket@GLIBC_2.2.5"])

    def test_another_library_is_found(self):
        found = self.found(self.files(add={"lib/toy.so": compiled(GOOD, "-lm")}))
        self.assertEqual(found, [f"{FILE}: the parser loads libm.so.6"])

    def test_a_link_is_found(self):
        found = self.found(self.files(), link="queries/locals.scm")
        self.assertEqual(found, [f"{FILE}: queries/locals.scm shouldn't be there"])

    def test_a_path_that_leaves_the_folder_is_found(self):
        found = self.found(self.files(add={"queries/../../x.scm": b""}))
        self.assertEqual(found, [f"{FILE}: queries/../../x.scm shouldn't be there"])

    def test_a_second_parser_is_found(self):
        found = self.found(self.files(add={"lib/other.so": self.parser}))
        self.assertEqual(found, [f"{FILE}: 2 parsers instead of one"])

    def test_a_missing_license_is_found(self):
        files = self.files()
        del files["licenses/LICENSE"]
        self.assertEqual(self.found(files), [f"{FILE}: no license"])

    def test_missing_colors_are_found(self):
        files = self.files()
        del files["queries/highlights.scm"]
        self.assertEqual(self.found(files), [f"{FILE}: no queries/highlights.scm"])


if __name__ == "__main__":
    unittest.main()
