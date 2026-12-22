# bhint

Lightweight native inline autosuggestions for Bash, written in C. No daemon, no framework, just hints.

I got tired of retyping commands in Bash. Inline suggestions are useful every
day, and I wanted them in the shell I already use. There is no need to switch
to Zsh or learn a new shell for this one feature.

## Install

From this checkout, run:

```bash
./install.sh
```

The installer puts `bhint.so` in `~/.local/lib/bhint/` and offers to add a
startup block to `~/.bashrc`. It also offers optional Tab acceptance and reports
any Tab binding it finds in `~/.bashrc`. It backs up the file first. Open a new Bash
terminal or run `source ~/.bashrc` to load it in your current Bash session.
Use `./install.sh --no-configure` to skip the startup block.

To load it manually:

```bash
enable -f "$HOME/.local/lib/bhint/bhint.so" bhint
bhint enable
```

## Use

Start typing a command. **bhint searches your Bash history newest first.**
If you ran `git status --short` after `git status --branch`, typing
`git status` suggests ` --short`.

- **Right Arrow** at the end of the line accepts the visible suggestion.
- **Tab** can accept hints if you opt in. Tab still completes normally when
  there is no visible hint.
- **Enter** runs only the text already in your command line.
- **Ctrl+C** clears the line and the suggestion.

Suggestions use the history your Bash session already has in memory,
including commands you run in that session. bhint keeps no separate history.
It skips empty input, exact matches, and suffixes with control characters or
line breaks.

Use `bhint enable`, `bhint disable`, or `bhint status`. See `bhint --help` for
usage and `bhint --version` for the version.

To enable Tab manually, set `export BHINT_TAB=1` before `bhint enable`.
This works with Bash's standard Tab binding.

Hints are dim by default. To change the color, put
`export BHINT_COLOR='2;90'` before the bhint block in `~/.bashrc`.
If bhint is already enabled, disable and enable it again after setting the
variable.

## Remove

Run `./uninstall.sh` to remove the library and its startup block. Backups stay
in place. Run `bhint disable` in any open Bash session where it is active.

## Requirements and limits

Tested on Arch Linux with Bash 5.3.20 and GNU Readline 8.3. Building requires
a C compiler, a GNU-compatible ELF linker, GNU Make, pkg-config, and headers
that match your Bash and Readline. Bash must support loadable builtins and
expose the Readline symbols bhint uses. Python 3 is needed for the tests.

bhint supports Emacs editing mode and preserves custom Tab and Right Arrow bindings.
It temporarily supplies the suggestion to Readline's renderer and restores
the original line before processing input. Coloring and signal cleanup use
private Readline 8.3 interfaces.

<details>
<summary>Build and packaging options</summary>

- Run `make` to build `bhint.so`.
- Set `BASH_CFLAGS` if your Bash development headers come without `bash.pc`.
- Use `make install PREFIX=/usr` for a system install. Add
  `DESTDIR=/path/to/staging` for packaging. `LIBDIR` overrides the library
  directory. `make uninstall` takes the same options.
- `enable -d bhint` removes the builtin from a running shell and restores its
  hooks and bindings. The module stays mapped until that shell exits so saved
  callback addresses stay valid.

[Bash 5.3 source](https://ftp.gnu.org/gnu/bash/bash-5.3.tar.gz) ·
[Readline manual](https://tiswww.case.edu/php/chet/readline/readline.html) ·
[GNU History manual](https://tiswww.case.edu/php/chet/readline/history.html)

</details>

## Contribute

Run `make test` before submitting a change and use Conventional Commits.
Run `make clean && make DEBUG=1 test` for UndefinedBehaviorSanitizer.

GitHub Actions builds and tests pushes and pull requests targeting `master`.
After CI passes on `master`, Release Please proposes a version and changelog
in a `chore: release` PR. Once that PR merges and passes CI, it creates the
version tag and a GitHub source release.

## Benchmarks

<details>
<summary>Results and how to reproduce them</summary>

After `make test`, run `./tests/match --benchmark` for direct lookup timings
or `python3 tests/benchmark.py /path/to/ble.sh` with ble.sh v0.4.0-devel3.

Medians of three runs on an Arch Linux Ryzen 7 PRO 4750U. Each editor preloads
the same history. Startup includes PTY launch and history setup. PSS is
measured before typing. Hit and miss measure time to first terminal output.
CPU time covers 200 paced keys, including reaped child processes, at 10 ms
resolution.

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

</details>

## License

Original bhint code is available under the [MIT license](LICENSE). Bash and GNU
Readline are GPL-covered dependencies. The FSF treats plugins that dynamically
link and exchange function calls and data with a GPL host as part of a combined
work. MIT is GPL-compatible. Distribution of a combined work can still require
GPL licensing for the combination, preservation of notices, and provision of
Corresponding Source. Review the distribution format and its obligations
before shipping a binary. [GNU GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html#GPLPlugins)
