"""Linux PTY benchmark. Pass a path to an unpacked ble.sh release."""
import argparse
import errno
import os
from pathlib import Path
import pty
import select
import shlex
import signal
import statistics
import tempfile
import time

from test import ROOT


def output(fd, timeout):
    if not select.select([fd], [], [], timeout)[0]:
        return b""
    try:
        data = os.read(fd, 65536)
    except OSError as error:
        if error.errno != errno.EIO:
            raise
        data = b""
    if not data:
        raise RuntimeError("shell closed the terminal")
    return data


def drain(fd):
    while output(fd, 0.005):
        pass


def cpu_ticks(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return sum(map(int, fields[11:15]))


def pss(pid):
    for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
        if line.startswith("Pss:"):
            return int(line.split()[1])
    raise RuntimeError("Pss unavailable")


def sample(home, history_size, setup, keys):
    rc = home / "rc"
    rc.write_text(
        "PS1='BENCH> '\n"
        "builtin history -r\n"
        + "[[ $(builtin history 1) == *'echo bench TARGET' ]] || exit 41\n"
        + setup + "\n"
    )
    env = dict(PATH=os.environ["PATH"], HOME=str(home), LC_ALL="C.UTF-8",
               TERM="xterm", XDG_CACHE_HOME=str(home / "cache"), INPUTRC="/dev/null", HISTFILE=str(home / "history"),
               HISTSIZE=str(history_size), HISTFILESIZE=str(history_size))
    begin = time.perf_counter_ns()
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(home)
        os.execvpe("bash", ["bash", "--noprofile", "--rcfile", str(rc), "-i"], env)
    try:
        received = bytearray()
        deadline = time.monotonic() + 15
        while b"BENCH> " not in received:
            if time.monotonic() > deadline:
                raise RuntimeError(f"no prompt: {received!r}")
            try:
                received.extend(output(fd, 0.1))
            except RuntimeError as error:
                raise RuntimeError(f"shell exited before prompt: {received!r}") from error
        startup = (time.perf_counter_ns() - begin) / 1e6
        drain(fd)
        memory = pss(pid)
        timings = []
        before = cpu_ticks(pid)
        for prefix in (b"echo bench T", b"echo bench Q"):
            os.write(fd, b"\x15" + prefix)
            if not output(fd, 2):
                raise RuntimeError("shell did not echo prefix")
            drain(fd)
            latency = []
            for index in range(keys):
                begin = time.perf_counter_ns()
                os.write(fd, b"A" if index % 2 == 0 else b"\x7f")
                if not output(fd, 2):
                    raise RuntimeError("shell did not echo key")
                latency.append((time.perf_counter_ns() - begin) / 1e3)
                drain(fd)
            timings.append(statistics.median(latency))
        cpu = (cpu_ticks(pid) - before) * 1e3 / os.sysconf("SC_CLK_TCK")
        return startup, memory, *timings, cpu
    finally:
        os.kill(pid, signal.SIGKILL)
        os.close(fd)
        os.waitpid(pid, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ble", type=lambda path: Path(path).resolve())
    parser.add_argument("--keys", type=int, default=100)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    if args.keys < 2 or args.runs < 1 or not args.ble.is_file():
        parser.error("provide a readable ble.sh file and positive sample counts")
    setups = {
        "Bash": "",
        "bhint": f"enable -f {shlex.quote(str(ROOT / 'bhint.so'))} bhint && bhint enable || exit 42",
        "ble.sh": (
            f"source {shlex.quote(str(args.ble))} --attach=none || exit 43\n"
            "bleopt history_lazyload= history_limit_length=$HISTSIZE\n"
            "ble/history/initialize; ble/history/get-count -v count || exit 44\n"
            "((count == HISTSIZE)) || { echo \"ble history: $count/$HISTSIZE\"; exit 45; }\n"
            "ble-attach || exit 46"
        ),
    }
    print("history editor startup_ms PSS_KiB hit_us miss_us typing_CPU_ms", flush=True)
    with tempfile.TemporaryDirectory() as directory:
        home = Path(directory)
        for size in (1000, 100000):
            with (home / "history").open("w") as history:
                for index in range(size - 1):
                    history.write(f"echo bench entry {index:06}\n")
                history.write("echo bench TARGET\n")
            for name, setup in setups.items():
                results = [sample(home, size, setup, args.keys) for _ in range(args.runs)]
                medians = (statistics.median(values) for values in zip(*results))
                print(size, name, *(f"{value:.1f}" for value in medians), flush=True)


if __name__ == "__main__":
    main()
