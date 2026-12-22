import fcntl
import os
from pathlib import Path
import pty
import select
import signal
import struct
import termios
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
RIGHT = b"\x1b[C"
LEFT = b"\x1b[D"
DIM = b"\x1b[2m"


class Interactive(unittest.TestCase):
    def setUp(self):
        environment = dict(os.environ, TERM="xterm", INPUTRC="/dev/null",
                           HISTFILE="/dev/null", PS1="P> ", PS2="C> ",
                           LC_ALL="C.UTF-8")
        environment.pop("BHINT_TAB", None)
        if preload := environment.pop("BHINT_TEST_PRELOAD", ""):
            environment["LD_PRELOAD"] = preload
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.chdir(ROOT)
            os.execvpe("bash", ["bash", "--noprofile", "--norc", "-i"], environment)
        self.addCleanup(self.close_shell)
        self.resize(80)
        self.assertIn(b"P> ", self.read())

    def close_shell(self):
        os.close(self.fd)
        try:
            os.kill(self.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        os.waitpid(self.pid, 0)

    def read(self):
        output = bytearray()
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            if not select.select([self.fd], [], [], 0.06 if output else 0.25)[0]:
                break
            try:
                output.extend(os.read(self.fd, 65536))
            except OSError as error:
                if error.errno != 5:
                    raise
                break
        return bytes(output)

    def send(self, data):
        os.write(self.fd, data)
        return self.read()

    def resize(self, cols):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, cols, 0, 0))

    def setup_history(self, commands):
        command = ("set -o emacs; enable -f ./bhint.so bhint && bhint enable; "
                   "bind '\"\\e[3~\": delete-char'; history -c")
        self.assertNotIn(b"bhint: ", self.send(command.encode() + b"\n"))
        self.send(commands.encode() + b"\n")

    def test_render_accept_and_enter(self):
        self.setup_history("history -s 'echo old'; history -s 'echo newest'")
        self.assertIn(DIM + b" newest", self.send(b"echo"))
        self.assertNotIn(b"\rnewest\r\n", self.send(b"\n"))
        self.assertIn(DIM + b" newest", self.send(b"echo"))
        self.send(RIGHT)
        self.assertIn(b"\rnewest\r\n", self.send(b"\n"))

    def test_tab_is_off_by_default(self):
        self.setup_history("history -s 'echo suffix'")
        self.assertIn(DIM + b" suffix", self.send(b"echo"))
        self.assertIn(b"src/", self.send(b"\x15ls sr\t"))
        self.send(b"\x03")
        self.assertIn(DIM + b" suffix", self.send(b"echo"))
        self.send(b"\t")
        self.assertNotIn(b"\rsuffix\r\n", self.send(b"\n"))

    def test_tab_accepts_hint_and_preserves_repeated_completion(self):
        self.send(b"export BHINT_TAB=1\n")
        self.setup_history("history -s 'echo suffix'; complete -W 'alpha alpine' demo")
        self.assertIn(DIM + b" suffix", self.send(b"echo"))
        self.send(b"\t")
        self.assertIn(b"\rsuffix\r\n", self.send(b"\n"))

        self.send(b"demo alp")
        self.assertNotIn(b"alpine", self.send(b"\t"))
        self.assertIn(b"alpine", self.send(b"\t"))
        self.send(b"\x03")

        self.send(b"bhint disable\n")
        self.assertIn(b"src/", self.send(b"ls sr\t"))

    def test_editing_and_cancel(self):
        self.setup_history("history -s 'echo suffix'")
        self.send(b"eccho")
        self.send(LEFT * 3 + b"\x1b[3~")
        self.send(RIGHT * 2)
        self.assertIn(DIM, self.send(b" \x7f"))
        cancelled = self.send(b"\x03")
        self.assertIn(b"\x1b[K", cancelled)
        self.assertIn(b"P> ", cancelled)
        self.assertIn(b"exit", self.send(b"\x04"))

    def test_utf8_and_controls(self):
        self.setup_history("history -s 'echo café crème'; "
                           "history -s $'echo café \\e]0;UNSAFE\\a'")
        output = self.send("echo café".encode())
        self.assertIn(DIM + " crème".encode(), output)
        self.assertNotIn(b"UNSAFE", output)

    def test_wrap_resize_completion_multiline_and_history(self):
        tail = "x" * 100
        self.setup_history(f"history -s 'echo {tail}'")
        self.resize(30)
        self.assertIn(DIM, self.send(b"echo x"))
        self.resize(45)
        self.read()
        self.send(RIGHT)
        self.assertIn(tail.encode(), self.send(b"\n"))
        self.send(b"\x1b[A")
        self.assertIn(tail.encode(), self.send(b"\n"))
        self.assertIn(b"src/", self.send(b"ls sr\t"))
        self.send(b"\x03")
        self.assertIn(b"C> ", self.send(b"printf '%s\\n' \\\n"))
        self.assertIn(b"\rhello\r\n", self.send(b"hello\n"))

    def test_custom_arrow_and_color(self):
        self.send(b"""bind '"\\e[C": beginning-of-line'; export BHINT_COLOR=90\n""")
        self.setup_history("history -s 'echo suffix'")
        self.assertIn(b"\x1b[90m suffix", self.send(b"echo"))
        self.send(RIGHT)
        self.send(b"#")
        self.assertNotIn(b"command not found", self.send(b"\n"))
        self.assertIn(b"\\e[C", self.send(b"bhint disable; bind -q beginning-of-line\n"))

    def test_custom_tab_is_preserved(self):
        self.send(b"""export BHINT_TAB=1; bind '"\\C-i": beginning-of-line'\n""")
        self.setup_history("history -s 'echo suffix'")
        self.assertIn(DIM + b" suffix", self.send(b"echo"))
        self.send(b"\t#")
        self.assertNotIn(b"command not found", self.send(b"\n"))
        self.assertIn(b"\\C-i", self.send(b"bhint disable; bind -q beginning-of-line\n"))

    def test_lifecycle(self):
        self.setup_history("history -s 'echo suffix'")
        version = (ROOT / "VERSION").read_bytes().strip()
        self.assertIn(b"\rbhint " + version + b"\r\n",
                      self.send(b"bhint --version\n"))
        self.assertIn(b"\renabled\r\n", self.send(b"bhint enable; bhint status\n"))
        self.assertIn(b"\rdisabled\r\n",
                      self.send(b"bhint disable; bhint disable; bhint status\n"))
        self.assertNotIn(DIM, self.send(b"echo"))
        self.send(b"\x03")
        self.assertIn(b"forward-char", self.send(b"bind -q forward-char\n"))
        self.send(b"bhint enable; enable -d bhint; enable -f ./bhint.so bhint\n")
        self.assertIn(b"\rdisabled\r\n", self.send(b"bhint status\n"))


if __name__ == "__main__":
    unittest.main()
