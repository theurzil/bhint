# bhint

Lightweight native inline autosuggestions for Bash, written in C. No daemon, no framework, just hints.

bhint surfaces matches from the history already loaded by Bash. It runs as a
loadable builtin inside the shell and lets GNU Readline handle editing and
terminal layout.

## Build and install

The tested platform is Arch Linux x86-64 with Bash 5.3.20 and GNU Readline 8.3.
Use Bash 5.3 with loadable builtins enabled, GNU Readline 8.3, and development
headers matching the installed Bash and Readline. The build also needs a C
compiler, a GNU-compatible ELF linker, GNU Make, and pkg-config. Python 3 is
needed for the tests and PTY benchmark.

Run `./install.sh` from the checkout. It installs
`~/.local/lib/bhint/bhint.so` and offers to configure `~/.bashrc` when run
interactively. Use `--configure` to opt in or `--no-configure` to skip the edit.
Configuration changes are backed up beside `~/.bashrc`.

To load manually in an interactive session, run:

```bash
enable -f "$HOME/.local/lib/bhint/bhint.so" bhint
bhint enable
```

For system or package installation, use `make install PREFIX=/usr` and add
`DESTDIR=/path/to/staging` when staging a package. `LIBDIR` overrides the
library directory. `make uninstall` accepts the same path options. Set
`BASH_CFLAGS` to the include and config flags for your Bash development headers
if the package does not ship `bash.pc`.

## Use

Start typing a command. bhint displays the suffix of the most recent eligible
history entry that begins with the input. bhint skips empty input and entries
equal to the input. Press Right at the end of the line to accept the displayed hint.
Enter runs the input buffer. Ctrl+C clears the line.

`bhint enable` and `bhint disable` can be repeated in the same session.
`bhint status` prints the current state. `bhint --help` and
`bhint --version` show command information.

Export `BHINT_COLOR` before enabling to change the hint color. The default
is `2` for dim. For example, `export BHINT_COLOR='2;90'` uses dim bright
black on compatible terminals. Use SGR numbers separated by semicolons.
Disable and enable bhint again to apply a changed value.

Run `./uninstall.sh` to remove the user-local library and marked configuration
block. Backups are kept. In a running shell, `enable -d bhint` removes the
builtin and restores its Readline hooks and bindings. The shared object stays
mapped for the life of that shell so saved callback pointers remain safe.

## Compatibility and rendering

bhint supports the Emacs keymap. It wraps standard Right arrow bindings to
`forward-char` and leaves custom bindings intact. History suffixes containing
control characters, line breaks, or invalid multibyte text are skipped. Bash
continuation prompts keep their normal editing behavior. History matching uses
byte prefixes and the process locale validates suffix text.

Bash's builtin loader resolves symbols from the running process. A probe
verified this on the tested Bash build before the extension was implemented.
Bash builds that hide the relevant Readline symbols may reject the module at
load time. The build uses Bash and Readline headers and leaves Readline symbol
resolution to the host.

Readline exposes a redisplay hook, the input buffer and cursor positions,
editing and binding functions, and a history list. It has no public API for a
colored display-only suffix. bhint gives the existing renderer a temporary
buffer and marks its suffix as a colored region for that call. It restores the
real buffer before key dispatch and uses `rl_insert_text()` on acceptance.
The renderer's private region colors and signal cleanup hook make this
specific to Readline 8.3. A separate terminal renderer would need to duplicate
Readline's cursor and wrapping logic. An upstream display-only suffix API
could remove the private symbol dependency.

Source and API references
([Bash manual](https://www.gnu.org/software/bash/manual/bash.pdf),
[GNU Bash 5.3 source archive](https://ftp.gnu.org/gnu/bash/bash-5.3.tar.gz),
[Readline manual](https://tiswww.case.edu/php/chet/readline/readline.html),
[GNU History manual](https://tiswww.case.edu/php/chet/readline/history.html)).

## Tests and contributing

Run `make test` for the C matcher tests, interactive Bash PTY tests, and
installation checks. Use `make clean && make DEBUG=1 test` for UndefinedBehaviorSanitizer
with a compiler that supports it. Keep changes focused, validate them with
`make test`, and use Conventional Commits.

## Benchmarks

Run `./tests/match --benchmark` after `make test` to time the matcher directly.
Run `python3 tests/benchmark.py /path/to/ble.sh` for the Linux PTY benchmark
with an unpacked ble.sh v0.4.0-devel3 release. The benchmark creates isolated
shell environments and gives each editor the same preloaded history. It
forces ble.sh to load its history before the first prompt and checks its entry count.

Measured on Arch Linux with a Ryzen 7 PRO 4750U. Values are medians of three
runs. Startup includes PTY launch and history setup. PSS is proportional set
size before typing. Hit and miss are key-to-first-terminal-output latency,
with a newest-entry match or a full-history miss. CPU time covers 200 paced
keystrokes and includes reaped child processes. Its resolution was 10 ms.

| History entries | Editor | Startup (ms) | PSS (KiB) | Hit (µs) | Miss (µs) | Typing CPU (ms) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1,000 | Bash | 23.7 | 1,826 | 174.0 | 191.3 | 10 |
| 1,000 | bhint | 23.7 | 1,911 | 192.2 | 212.1 | 20 |
| 1,000 | ble.sh | 237.6 | 11,834 | 12,054.9 | 12,264.2 | 3,740 |
| 100,000 | Bash | 71.6 | 14,130 | 181.2 | 193.8 | 10 |
| 100,000 | bhint | 69.4 | 14,354 | 175.9 | 1,747.8 | 160 |
| 100,000 | ble.sh | 1,095.3 | 37,385 | 15,026.6 | 12,929.9 | 4,200 |

The direct matcher averaged 0.168 µs per newest-entry hit and 4.55 µs per miss
at 1,000 entries. At 100,000 entries it averaged 0.107 µs per newest-entry hit
and 1,010 µs per miss, over 5,000 lookups per case. A miss scans the full history.
These measurements describe one host and the tested configurations.

## License

Original bhint code is available under the [MIT license](LICENSE). Bash and GNU
Readline are GPL-covered dependencies. The FSF treats plugins that dynamically
link and exchange function calls and data with a GPL host as part of a combined
work. MIT is GPL-compatible. Distribution of a combined work can still require
GPL licensing for the combination, preservation of notices, and provision of
Corresponding Source. Review the distribution format and its obligations
before shipping a binary. [GNU GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html#GPLPlugins)
