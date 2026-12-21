CC ?= cc
CFLAGS ?= -O2
BASH_CFLAGS ?= $(shell pkg-config --cflags bash 2>/dev/null)
PREFIX ?= /usr/local
LIBDIR ?= $(PREFIX)/lib/bhint
BHINT_VERSION = $(file <version.txt)
VERSION_FLAG = -DBHINT_VERSION='"$(BHINT_VERSION)"'
WARNINGS = -Wall -Wextra -Wpedantic

ifeq ($(DEBUG),1)
CFLAGS += -g -O1 -fsanitize=undefined -fno-sanitize-recover=all
endif

all: bhint.so

bhint.so: src/bhint.c version.txt
	@test -n "$(BASH_CFLAGS)" || { echo 'Bash development headers required. Set BASH_CFLAGS or install bash.pc.' >&2; exit 1; }
	$(CC) $(CPPFLAGS) $(BASH_CFLAGS) $(VERSION_FLAG) $(CFLAGS) $(WARNINGS) -fPIC -shared $(LDFLAGS) -Wl,-z,nodelete -o $@ $<

tests/match: tests/match.c src/bhint.c version.txt
	$(CC) $(CPPFLAGS) $(BASH_CFLAGS) $(VERSION_FLAG) $(CFLAGS) $(WARNINGS) -ffunction-sections -fdata-sections $(LDFLAGS) -Wl,--gc-sections -o $@ $< -lreadline

test: bhint.so tests/match
	./tests/match
	python3 -m unittest discover -s tests

install: bhint.so
	install -Dm755 bhint.so "$(DESTDIR)$(LIBDIR)/bhint.so"

uninstall:
	rm -f -- "$(DESTDIR)$(LIBDIR)/bhint.so"

clean:
	rm -f bhint.so tests/match

.PHONY: all test install uninstall clean
