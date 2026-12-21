#include "../src/bhint.c"
#include <assert.h>
#include <locale.h>
#include <time.h>

static void expect(const char *prefix, const char *expected)
{
    const char *suffix = find_suffix(prefix, strlen(prefix));
    assert(expected ? suffix && strcmp(suffix, expected) == 0 : suffix == NULL);
}

static void measure_lookup(void)
{
    const size_t repetitions = 5000;
    struct timespec begin, end;
    const char *volatile result;

    for (int size = 1000; size <= 100000; size *= 100) {
        clear_history();
        for (int index = 1; index < size; index++) {
            char entry[48];
            snprintf(entry, sizeof entry, "echo bench entry %06d", index);
            add_history(entry);
        }
        add_history("echo bench TARGET");
        const char *prefixes[] = {"echo bench T", "echo bench Q"};
        for (size_t mode = 0; mode < 2; mode++) {
            const char *prefix = prefixes[mode];
            size_t length = strlen(prefix);
            assert(clock_gettime(CLOCK_MONOTONIC, &begin) == 0);
            for (size_t attempt = 0; attempt < repetitions; attempt++)
                result = find_suffix(prefix, length);
            assert(clock_gettime(CLOCK_MONOTONIC, &end) == 0);
            assert((result != NULL) == (mode == 0));
            double elapsed = (end.tv_sec - begin.tv_sec) * 1e6 +
                             (end.tv_nsec - begin.tv_nsec) / 1e3;
            printf("%d %s %.3f us per lookup\n",
                   size, mode == 0 ? "newest hit" : "miss", elapsed / repetitions);
        }
    }
    clear_history();
}

int main(int argc, char **argv)
{
    assert(setlocale(LC_CTYPE, "C.UTF-8"));
    using_history();
    if (argc == 2 && strcmp(argv[1], "--benchmark") == 0) {
        measure_lookup();
        return 0;
    }
    expect("", NULL);
    expect("echo", NULL);
    add_history("echo first");
    add_history("echo last");
    add_history("echo last");
    expect("", NULL);
    expect("git", NULL);
    expect("echo", " last");
    expect("echo last", NULL);
    add_history("echo");
    expect("echo", " last");
    add_history("echo élan");
    add_history("echo é\033[31m");
    add_history("echo é\302\23331m");
    expect("echo é", "lan");

    char long_line[16385];
    memset(long_line, 'x', sizeof long_line - 1);
    long_line[sizeof long_line - 1] = 0;
    add_history(long_line);
    expect("xx", long_line + 2);
    clear_history();
    return 0;
}
