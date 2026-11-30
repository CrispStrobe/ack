#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <setjmp.h>
#include "f2c.h"
#include "fio.h"
#include "fmt.h"

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

int errno, cursor, scale;
flag cblank, cplus;
cilist *elist;
char *fmtbuf;
int (*doed)(), (*doned)(), (*doend)(), (*donewrec)(), (*dorevert)();
static jmp_buf failure;
static int allocation_calls, reject_allocation, diagnostic;
static int checks;

#define CHECK(x) do { ++checks; if (!(x)) { \
    puts("Fortran storage: failed"); return 1; } } while (0)

void *test_malloc(size_t size)
{
    ++allocation_calls;
    return reject_allocation ? NULL : malloc(size);
}

void test_free(void *p)
{
    free(p);
}

int fatal(int code, char *message)
{
    diagnostic = code;
    longjmp(failure, 1);
}

void sig_die(char *message, int kill)
{
    diagnostic = 300;
    longjmp(failure, 1);
}

int pars_f(char *);

static int parse(char *s)
{
    fmtbuf = s;
    return pars_f(s);
}

static void format(char *buffer, int count, char *tail)
{
    int i;
    strcpy(buffer, "(");
    for (i = 0; i < count; ++i) strcat(buffer, "X,");
    strcat(buffer, tail);
}

int main(void)
{
    char buffer[1024];
    int i, calls;
    struct syl *saved;
    unit *records[100];
    unit empty;

    CHECK(syl == NULL);
    reject_allocation = 1;
    if (!setjmp(failure)) {
        parse("(I6,1X,A12)");
        CHECK(0);
    }
    CHECK(diagnostic == 113 && syl == NULL);
    reject_allocation = 0;
    CHECK(parse("(I6,1X,A12)") == 0);
    CHECK(pc == (WRONG_EXPECTATION ? 8 : 7));
    CHECK(syl[0].op == RET && syl[2].op == I && syl[2].p1 == 6);
    CHECK(syl[3].op == X && syl[3].p1 == 1);
    CHECK(syl[5].op == AW && syl[5].p1 == 12 && syl[6].op == REVERT);

    /* A quoted string must use the new table after growth at this opcode. */
    format(buffer, 7, "'q',I2)");
    saved = syl;
    reject_allocation = 1;
    if (!setjmp(failure)) {
        parse(buffer);
        CHECK(0);
    }
    CHECK(diagnostic == 113 && syl == saved && syl[0].op == RET);
    reject_allocation = 0;
    CHECK(parse(buffer) == 0 && syl[8].op == APOS);
    CHECK(*(char **)&syl[8].p2 == strstr(buffer, "'q'"));

    /* Hollerith text has the same relocation hazard on the next growth. */
    format(buffer, 15, "3Habc,I2)");
    CHECK(parse(buffer) == 0 && syl[16].op == H && syl[16].p1 == 3);
    CHECK(*(char **)&syl[16].p2 == strstr(buffer, "abc"));

    format(buffer, 298, ")");
    CHECK(parse(buffer) == 0 && pc == 300);
    for (i = 1; i < 299; ++i) CHECK(syl[i].op == X);
    CHECK(syl[299].op == REVERT);
    format(buffer, 299, ")");
    if (!setjmp(failure)) {
        parse(buffer);
        CHECK(0);
    }
    CHECK(diagnostic == 300);
    calls = allocation_calls;
    CHECK(parse("(I2)") == 0 && pc == 4);
    CHECK(allocation_calls == calls);
    CHECK(parse("(I2") == -1);
    CHECK(parse("(2(I2,1X),A)") == 0);

    /* Inspection must not allocate, even for the highest valid unit. */
    calls = allocation_calls;
    for (i = 0; i < 100; ++i) CHECK(f77_find_unit(i) == NULL);
    CHECK(allocation_calls == calls);
    CHECK(f77_get_unit(-1) == NULL && f77_get_unit(100) == NULL);
    CHECK(f77_find_unit(-1) == NULL && f77_find_unit(100) == NULL);
    CHECK(f77_unit_number(NULL) == -1);

    reject_allocation = 1;
    CHECK(f77_get_unit(99) == NULL && f77_find_unit(99) == NULL);
    reject_allocation = 0;
    memset(&empty, 0, sizeof(empty));
    for (i = 0; i < 100; ++i) {
        records[i] = f77_get_unit(i);
        CHECK(records[i] != NULL);
        CHECK(!memcmp(records[i], &empty, sizeof(empty)));
        records[i]->url = i + 1;
    }
    calls = allocation_calls;
    for (i = 0; i < 100; ++i) {
        CHECK(f77_get_unit(i) == records[i]);
        CHECK(f77_find_unit(i) == records[i]);
        CHECK(records[i]->url == i + 1);
        CHECK(f77_unit_number(records[i]) == i);
    }
    CHECK(allocation_calls == calls);
    printf("Fortran storage: %d checks passed\n", checks);
    return 0;
}
