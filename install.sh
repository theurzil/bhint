#!/usr/bin/env bash
set -eu

usage() {
    printf 'Usage: %s [--configure|--no-configure]\n' "${0##*/}"
}

fail() {
    printf 'bhint: %s\n' "$*" >&2
    exit 1
}

action=install
configure=ask
case ${1-} in
    '') ;;
    --configure) configure=yes ;;
    --no-configure) configure=no ;;
    --remove) action=uninstall; configure=yes ;;
    --help|-h) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac
(( $# <= 1 )) || { usage >&2; exit 2; }

repository=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
library=$HOME/.local/lib/bhint/bhint.so
bashrc=$HOME/.bashrc
start='# >>> bhint >>>'
end='# <<< bhint <<<'

if [[ $action == install ]]; then
    command -v make >/dev/null || fail 'make is required'
    make -C "$repository" install LIBDIR="${library%/*}" DESTDIR= ||
        fail 'build or installation failed'
    printf 'Installed %s\n' "$library"
    if [[ $configure == ask && -t 0 ]]; then
        printf 'Configure ~/.bashrc? [y/N] '
        read -r answer || answer=
        [[ $answer != [yY] && $answer != [yY][eE][sS] ]] || configure=yes
    fi
    if [[ $configure != yes ]]; then
        exit 0
    fi
fi

if [[ -L $bashrc ]]; then
    bashrc=$(realpath -e -- "$bashrc") || fail 'cannot resolve ~/.bashrc'
fi
if [[ -e $bashrc && ! -f $bashrc ]]; then
    fail '~/.bashrc must be a regular file'
fi

if [[ -f $bashrc ]]; then
    blocks=$(awk -v start="$start" -v end="$end" '
        $0 == start { if (inside) exit 1; inside = 1; count++ }
        $0 == end { if (!inside) exit 1; inside = 0 }
        END { if (inside) exit 1; print count + 0 }
    ' "$bashrc") || fail 'malformed bhint markers in ~/.bashrc'
else
    blocks=0
fi

tab=no
if [[ $action == install ]]; then
    if [[ -f $bashrc ]] &&
       grep -Eiq '^[[:space:]]*bind[[:space:]].*(\\t|\\C-i|TAB)[^:]*:' "$bashrc"; then
        printf 'Tab is already bound in ~/.bashrc. bhint will use Right Arrow.\n'
    elif [[ $blocks == 0 && -t 0 ]]; then
        printf 'Use Tab to accept bhint suggestions too? [y/N] '
        read -r answer || answer=
        [[ $answer != [yY] && $answer != [yY][eE][sS] ]] || tab=yes
    fi
fi

if [[ $action == install && $blocks == 0 ]] ||
   [[ $action == uninstall && $blocks != 0 ]]; then
    temporary=$(mktemp -- "${bashrc}.bhint.XXXXXX")
    trap 'rm -f -- "$temporary"' EXIT
    if [[ -f $bashrc ]]; then
        backup=$(mktemp -- "${bashrc}.bhint-backup.XXXXXX")
        cp -p -- "$bashrc" "$backup"
        cp -p -- "$bashrc" "$temporary"
        printf 'Backed up %s to %s\n' "$bashrc" "$backup"
    fi
    if [[ $action == install ]]; then
        # A leading newline keeps a final unterminated line separate.
        if [[ -s $temporary && $(tail -c 1 -- "$temporary" | wc -l) == 0 ]]; then
            printf '\n' >> "$temporary"
        fi
        cat >> "$temporary" <<'BLOCK'
# >>> bhint >>>
if [[ $- == *i* ]] && [[ -r "$HOME/.local/lib/bhint/bhint.so" ]]; then
BLOCK
        if [[ $tab == yes ]]; then
            printf '    export BHINT_TAB=1\n' >> "$temporary"
        fi
        cat >> "$temporary" <<'BLOCK'
    enable -f "$HOME/.local/lib/bhint/bhint.so" bhint && bhint enable
fi
# <<< bhint <<<
BLOCK
    else
        sed '/^# >>> bhint >>>$/,/^# <<< bhint <<<$/{d;}' "$bashrc" > "$temporary"
    fi
    mv -f -- "$temporary" "$bashrc"
fi

if [[ $action == uninstall ]]; then
    rm -f -- "$library"
    printf 'Removed %s\n' "$library"
fi
