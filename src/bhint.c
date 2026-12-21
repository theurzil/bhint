#define _GNU_SOURCE 1
#include <limits.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <wctype.h>

#include "builtins.h"
#include <readline/readline.h>
#include <readline/history.h>

/* Readline 8.3 uses these colors for its active region face. */
extern char *_rl_active_region_start_color, *_rl_active_region_end_color;

extern int _rl_keep_mark_active;
extern void (*_rl_sigcleanup)(int, void *);

static bool enabled;
static char *display_buffer;
static size_t display_capacity;
static bool hint_drawn;
static bool hint_available;
static char color[40];
static Keymap emacs;
static const char *const arrows[] = {"\033[C", "\033OC"};
static int bound[sizeof arrows / sizeof *arrows];

static int printable(const char *text)
{
    mbstate_t state = {0};
    size_t remaining = strlen(text);

    while (remaining) {
        wchar_t character;
        size_t length = mbrtowc(&character, text, remaining, &state);
        if (length > remaining || !iswprint(character) ||
            character < 32 || (character >= 127 && character <= 159))
            return 0;
        text += length;
        remaining -= length;
    }
    return 1;
}

static const char *find_suffix(const char *prefix, size_t length)
{
    HIST_ENTRY **entries = history_list();

    if (!length || !entries)
        return NULL;
    for (int index = history_length; index > 0; index--) {
        const char *line = entries[index - 1]->line;
        if (strncmp(line, prefix, length) == 0 && line[length] &&
            printable(line + length))
            return line + length;
    }
    return NULL;
}

static void display(void)
{
    const char *suffix = NULL;
    hint_drawn = hint_available = false;
    if (enabled && rl_attempted_completion_function && RL_ISSTATE(RL_STATE_TERMPREPPED) &&
        !RL_ISSTATE(RL_STATE_DONE | RL_STATE_ISEARCH | RL_STATE_NSEARCH |
                    RL_STATE_SEARCH | RL_STATE_NUMERICARG | RL_STATE_COMPLETING |
                    RL_STATE_READSTR | RL_STATE_MACROINPUT |
                    RL_STATE_INPUTPENDING) &&
        !rl_done && rl_point == rl_end && rl_end > 0 &&
        rl_get_keymap() == emacs && !rl_mark_active_p() &&
        rl_prompt == rl_display_prompt)
        suffix = find_suffix(rl_line_buffer, (size_t)rl_end);

    if (!suffix) {
        rl_redisplay();
        return;
    }

    size_t length = strlen(suffix);
    if (length >= (size_t)(INT_MAX - rl_end)) {
        rl_redisplay();
        return;
    }
    size_t needed = (size_t)rl_end + length + 1;
    if (needed > display_capacity) {
        char *buffer = realloc(display_buffer, needed);
        if (!buffer) {
            rl_redisplay();
            return;
        }
        display_buffer = buffer;
        display_capacity = needed;
    }

    memcpy(display_buffer, rl_line_buffer, (size_t)rl_end);
    memcpy(display_buffer + rl_end, suffix, length + 1);

    /* Keep the temporary buffer and face scoped to this redisplay call. */
    sigset_t blocked, saved_mask;
    sigfillset(&blocked);
    if (sigprocmask(SIG_BLOCK, &blocked, &saved_mask) != 0) {
        rl_redisplay();
        return;
    }
    char *line = rl_line_buffer;
    int end = rl_end, mark = rl_mark;
    int keep_mark = _rl_keep_mark_active;
    char *start_color = _rl_active_region_start_color;
    char *end_color = _rl_active_region_end_color;
    rl_line_buffer = display_buffer;
    rl_end = (int)(needed - 1);
    rl_mark = rl_end;
    _rl_active_region_start_color = color;
    _rl_active_region_end_color = "\033[0m";
    rl_activate_mark();
    rl_redisplay();
    rl_deactivate_mark();
    _rl_keep_mark_active = keep_mark;
    _rl_active_region_start_color = start_color;
    _rl_active_region_end_color = end_color;
    rl_mark = mark;
    rl_end = end;
    rl_line_buffer = line;
    hint_drawn = hint_available = true;
    sigprocmask(SIG_SETMASK, &saved_mask, NULL);
}

static void clear_hint(void)
{
    if (hint_drawn) {
        hint_drawn = false;
        rl_redisplay();
    }
}

static void clear_interrupted_hint(int signal_number, void *argument)
{
    (void)signal_number;
    (void)argument;
    clear_hint();
}

static int read_key(FILE *stream)
{
    /* Readline runs its one-shot cleanup before moving the cursor on SIGINT. */
    if (hint_drawn && !_rl_sigcleanup)
        _rl_sigcleanup = clear_interrupted_hint;
    int key = rl_getc(stream);
    if (_rl_sigcleanup == clear_interrupted_hint)
        _rl_sigcleanup = NULL;

    /* Readline's final update and completion can bypass the redisplay hook. */
    clear_hint();
    return key;
}

static int accept(int count, int key)
{
    if (enabled && hint_available && count == 1 && rl_point == rl_end && rl_end > 0) {
        const char *suffix = find_suffix(rl_line_buffer, (size_t)rl_end);
        if (suffix && strlen(suffix) < (size_t)(INT_MAX - rl_end)) {
            rl_insert_text(suffix);
            return 0;
        }
    }
    return rl_forward_char(count, key);
}

static void disable(void)
{
    if (!enabled)
        return;
    if (rl_redisplay_function == display)
        rl_redisplay_function = rl_redisplay;
    if (rl_getc_function == read_key)
        rl_getc_function = rl_getc;
    for (size_t index = 0; index < sizeof arrows / sizeof *arrows; index++) {
        int type;
        if (bound[index] && rl_function_of_keyseq(arrows[index], emacs, &type) == accept &&
            type == ISFUNC)
            rl_bind_keyseq_in_map(arrows[index], rl_forward_char, emacs);
        bound[index] = 0;
    }
    if (_rl_sigcleanup == clear_interrupted_hint)
        _rl_sigcleanup = NULL;
    enabled = false;
    hint_drawn = hint_available = false;
    free(display_buffer);
    display_buffer = NULL;
    display_capacity = 0;
}

static int start(void)
{
    if (enabled)
        return 0;
    if (rl_readline_version != 0x0803) {
        fprintf(stderr, "bhint: GNU Readline 8.3 required\n");
        return 1;
    }
    if (rl_initialize() != 0 || rl_redisplay_function != rl_redisplay ||
        rl_getc_function != rl_getc) {
        fprintf(stderr, "bhint: standard Readline redisplay and input hooks required\n");
        return 1;
    }

    const char *setting = getenv("BHINT_COLOR");
    if (!setting)
        setting = "2";
    size_t length = strlen(setting);
    if (!length || length > 32 || strspn(setting, "0123456789;") != length) {
        fprintf(stderr, "bhint: BHINT_COLOR must contain SGR numbers separated by semicolons\n");
        return 1;
    }
    snprintf(color, sizeof color, "\033[%sm", setting);
    emacs = rl_get_keymap_by_name("emacs-standard");
    for (size_t index = 0; index < sizeof arrows / sizeof *arrows; index++) {
        int type;
        if (rl_function_of_keyseq(arrows[index], emacs, &type) == rl_forward_char &&
            type == ISFUNC &&
            rl_bind_keyseq_in_map(arrows[index], accept, emacs) == 0)
            bound[index] = 1;
    }
    enabled = true;
    rl_redisplay_function = display;
    rl_getc_function = read_key;
    return 0;
}

static int bhint_builtin(WORD_LIST *args)
{
    if (args && !args->next) {
        const char *command = args->word->word;
        if (!strcmp(command, "enable"))
            return start();
        if (!strcmp(command, "disable")) {
            disable();
            return 0;
        }
        if (!strcmp(command, "status")) {
            puts(enabled ? "enabled" : "disabled");
            return 0;
        }
        if (!strcmp(command, "--version")) {
            puts("bhint " BHINT_VERSION);
            return 0;
        }
        if (!strcmp(command, "--help")) {
            puts("Usage: bhint {enable|disable|status|--help|--version}");
            return 0;
        }
    }
    fputs("Usage: bhint {enable|disable|status|--help|--version}\n", stderr);
    return 2;
}

void bhint_builtin_unload(char *name)
{
    (void)name;
    disable();
}

static char *help[] = {"Show inline suggestions from Bash history.", NULL};
struct builtin bhint_struct = {
    "bhint", bhint_builtin, BUILTIN_ENABLED, help,
    "bhint {enable|disable|status|--help|--version}", NULL
};
