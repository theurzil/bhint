import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test import ROOT


class Installation(unittest.TestCase):
    def test_user_and_packaging_install(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            env = dict(os.environ, HOME=directory)
            rc = home / ".bashrc"
            rc.write_bytes(b"# Existing content\nexport EXAMPLE=yes\n")
            original = rc.read_bytes()
            library = home / ".local/lib/bhint/bhint.so"

            def run(*command):
                subprocess.run(command, cwd=ROOT, env=env, check=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            run("./install.sh", "--no-configure")
            self.assertTrue(library.is_file())
            self.assertEqual(rc.read_bytes(), original)
            run("./install.sh", "--configure")
            configured = rc.read_bytes()
            self.assertTrue(configured.startswith(original))
            shell = subprocess.run(
                ["bash", "--noprofile", "--rcfile", str(rc), "-ic", "bhint status"],
                env=env, check=True, capture_output=True,
            )
            self.assertEqual(shell.stdout, b"enabled\n")
            self.assertEqual(configured.count(b"# >>> bhint >>>"), 1)
            self.assertEqual(len(list(home.glob(".bashrc.bhint-backup.*"))), 1)
            run("./install.sh", "--configure")
            self.assertEqual(rc.read_bytes(), configured)
            run("./uninstall.sh")
            run("./uninstall.sh")
            self.assertFalse(library.exists())
            self.assertEqual(rc.read_bytes(), original)
            run("make", "install", f"DESTDIR={home}", "PREFIX=/usr")
            packaged = home / "usr/lib/bhint/bhint.so"
            self.assertTrue(packaged.is_file())
            run("make", "uninstall", f"DESTDIR={home}", "PREFIX=/usr")
            self.assertFalse(packaged.exists())

