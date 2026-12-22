import os
from pathlib import Path
import pty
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
            self.assertNotIn(b"BHINT_TAB", configured)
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

    def test_installer_offers_tab_on_a_terminal(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, HOME=directory)
            master, terminal = pty.openpty()
            try:
                with subprocess.Popen(
                    ["./install.sh"], cwd=ROOT, env=env, stdin=terminal,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                ) as process:
                    os.write(master, b"y\ny\n")
                    output, error = process.communicate(timeout=10)
                    self.assertEqual(process.returncode, 0, error)
            finally:
                os.close(master)
                os.close(terminal)
            self.assertIn(b"Use Tab to accept bhint suggestions too?", output)
            self.assertIn(b"export BHINT_TAB=1", (Path(directory) / ".bashrc").read_bytes())

    def test_installer_preserves_existing_tab_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            rc = Path(directory) / ".bashrc"
            binding = rb"""bind '"\t": menu-complete'""" + b"\n"
            rc.write_bytes(binding)
            result = subprocess.run(
                ["./install.sh", "--configure"], cwd=ROOT,
                env=dict(os.environ, HOME=directory), check=True,
                capture_output=True,
            )
            self.assertIn(b"Tab is already bound", result.stdout)
            self.assertTrue(rc.read_bytes().startswith(binding))
            self.assertNotIn(b"BHINT_TAB", rc.read_bytes())

