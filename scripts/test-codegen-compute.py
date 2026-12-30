#!/usr/bin/env python3
"""Verify mach/proto/{ncg,cg} compute.c width boundaries and fillem.c edge cases."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

STUB_TABLES_H = """\
#ifndef TEST_TABLES_H
#define TEST_TABLES_H
#define TEM_WSIZE 4
#define TEM_PSIZE 4
#define TOKENSIZE 4
#define NREGS 4
#define MAXMEMBERS 0
#define REGSETSIZE 1
#define SETSIZE 1
#define LONGESTPATTERN 4
#define MAXALLREG 4
#define MAXCREG 4
#define MAXPROCARG 4
#define NORETURN _Noreturn
#endif
"""

HARNESS_C = r"""
#include <assert.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "param.h"
#include "tables.h"
#include "types.h"
#ifdef TEST_NCG
#include <cgg_cg.h>
#else
#include <cg_pattern.h>
#endif
#include "data.h"
#include "result.h"
#include "glosym.h"
#include "extern.h"
#ifndef TEST_NCG
#include "subr.h"
extern string tostring(word);
#endif

int stackheight = 0;
token_t fakestack[MAXFSTACK];
int allreg[MAXALLREG];
token_p curtoken = NULL;
result_t dollar[LONGESTPATTERN];
struct emline emlines[MAXEMLINES];
struct emline *saveemp = emlines;
struct reginfo machregs[NREGS];
tkdef_t tokens[4];
node_t enodes[32];
string codestrings[4] = { "", "s1", "s2", "s3" };

static char strpool[4096];
static size_t strpool_pos = 0;

char *salloc(int size)
{
	char *p;
	assert(size >= 0 && strpool_pos + (size_t)size + 1 <= sizeof(strpool));
	p = strpool + strpool_pos;
	strpool_pos += (size_t)size + 1;
	memset(p, 0, (size_t)size + 1);
	return p;
}

glosym_p lookglo(string name)
{
	(void)name;
	return NULL;
}

#ifdef TEST_NCG
NORETURN void fatal(const char *s, ...)
#else
void fatal(char *s, ...)
#endif
{
	fprintf(stderr, "unexpected fatal: %s\n", s);
	exit(2);
}

#ifndef TEST_NCG
void badassertion(char *s, char *f, int l)
{
	fprintf(stderr, "assertion failed: %s at %s:%d\n", s, f, l);
	exit(2);
}
#endif

static result_t eval_node(node_p n)
{
#ifdef TEST_NCG
	result_t r;
	compute(n, &r);
	return r;
#else
	return compute(n);
#endif
}

static result_t eval_bin(int op, word a, word b)
{
	dollar[0].e_typ = EV_INT;
	dollar[0].e_v.e_con = a;
	dollar[1].e_typ = EV_INT;
	dollar[1].e_v.e_con = b;
	enodes[0].ex_operator = EX_ARG;
	enodes[0].ex_lnode = 1;
	enodes[0].ex_rnode = 0;
	enodes[1].ex_operator = EX_ARG;
	enodes[1].ex_lnode = 2;
	enodes[1].ex_rnode = 0;
	enodes[2].ex_operator = op;
	enodes[2].ex_lnode = 0;
	enodes[2].ex_rnode = 1;
	return eval_node(&enodes[2]);
}

static result_t eval_un(int op, word a)
{
	dollar[0].e_typ = EV_INT;
	dollar[0].e_v.e_con = a;
	enodes[0].ex_operator = EX_ARG;
	enodes[0].ex_lnode = 1;
	enodes[0].ex_rnode = 0;
	enodes[1].ex_operator = op;
	enodes[1].ex_lnode = 0;
	enodes[1].ex_rnode = 0;
	return eval_node(&enodes[1]);
}

static void check_int(const char *label, result_t r, word want)
{
	if (r.e_typ != EV_INT || r.e_v.e_con != want) {
		fprintf(stderr, "FAIL %s: typ=%d val=%ld want=%ld\n",
			label, r.e_typ, (long)r.e_v.e_con, (long)want);
		exit(1);
	}
}

static void check_undef(const char *label, result_t r)
{
	if (r.e_typ != EV_UNDEF) {
		fprintf(stderr, "FAIL %s: expected EV_UNDEF, got typ=%d val=%ld\n",
			label, r.e_typ, (long)r.e_v.e_con);
		exit(1);
	}
}

#ifdef TEST_NCG
int Debug;

NORETURN void error(const char *s, ...)
{
	fatal(s);
}

static void check_addresses(void)
{
	char name[500], expected[540];
	memset(name, 'x', sizeof(name) - 1);
	name[sizeof(name) - 1] = 0;
	address_t ad = { name, LONG_MIN };
	snprintf(expected, sizeof(expected), "%s %ld", name, LONG_MIN);
	assert(strcmp(ad2str(ad), expected) == 0);
	ad.ea_off = LONG_MAX;
	snprintf(expected, sizeof(expected), "%s+%ld", name, LONG_MAX);
	assert(strcmp(ad2str(ad), expected) == 0);
	ad.ea_off = 0;
	assert(strcmp(ad2str(ad), name) == 0);
	ad.ea_str = NULL;
	assert(strcmp(ad2str(ad), "0") == 0);
}
#endif

int main(void)
{
	const word word_bits = (word)(8 * sizeof(unsigned long));
	result_t r;

#ifdef TEST_NCG
	check_addresses();
#endif

	/* EX_CON 32-bit sign-extended assembly */
	enodes[0].ex_operator = EX_CON;
	enodes[0].ex_lnode = 0x5678;
	enodes[0].ex_rnode = 0x1234;
	check_int("EX_CON pos", eval_node(&enodes[0]), 0x12345678L);

	enodes[0].ex_lnode = -1;
	enodes[0].ex_rnode = -1;
	check_int("EX_CON -1", eval_node(&enodes[0]), -1L);

	enodes[0].ex_lnode = 0;
	enodes[0].ex_rnode = (short)-32768;
	check_int("EX_CON INT32_MIN", eval_node(&enodes[0]), (word)INT32_MIN);

	enodes[0].ex_lnode = -1;
	enodes[0].ex_rnode = 0x7fff;
	check_int("EX_CON INT32_MAX", eval_node(&enodes[0]), (word)INT32_MAX);

	/* EX_SFIT boundaries */
	check_int("SFIT width 0", eval_bin(EX_SFIT, 0, 0), 0);
	check_int("SFIT width -1", eval_bin(EX_SFIT, 0, -1), 0);
	check_int("SFIT 1-bit -1", eval_bin(EX_SFIT, -1, 1), 1);
	check_int("SFIT 1-bit 0", eval_bin(EX_SFIT, 0, 1), 1);
	check_int("SFIT 1-bit 1", eval_bin(EX_SFIT, 1, 1), 0);
	check_int("SFIT 8-bit -128", eval_bin(EX_SFIT, -128, 8), 1);
	check_int("SFIT 8-bit 127", eval_bin(EX_SFIT, 127, 8), 1);
	check_int("SFIT 8-bit -129", eval_bin(EX_SFIT, -129, 8), 0);
	check_int("SFIT 8-bit 128", eval_bin(EX_SFIT, 128, 8), 0);
	check_int("SFIT 16-bit -32768", eval_bin(EX_SFIT, -32768, 16), 1);
	check_int("SFIT 16-bit 32767", eval_bin(EX_SFIT, 32767, 16), 1);
	check_int("SFIT 16-bit 32768", eval_bin(EX_SFIT, 32768, 16), 0);
	check_int("SFIT 32-bit INT32_MIN", eval_bin(EX_SFIT, INT32_MIN, 32), 1);
	check_int("SFIT 32-bit INT32_MAX", eval_bin(EX_SFIT, INT32_MAX, 32), 1);
	check_int("SFIT 64-bit LONG_MIN", eval_bin(EX_SFIT, LONG_MIN, 64), 1);
	check_int("SFIT 65-bit LONG_MIN", eval_bin(EX_SFIT, LONG_MIN, 65), 1);
#if LONG_MAX > INT32_MAX
	check_int("SFIT 32-bit 2^31", eval_bin(EX_SFIT, (word)INT32_MAX + 1, 32), 0);
	check_int("SFIT 32-bit -2^31-1", eval_bin(EX_SFIT, (word)INT32_MIN - 1, 32), 0);
	check_int("SFIT 63-bit LONG_MIN", eval_bin(EX_SFIT, LONG_MIN, 63), 0);
#endif

	/* EX_UFIT boundaries */
	check_int("UFIT width -1", eval_bin(EX_UFIT, 0, -1), 0);
	check_int("UFIT width 0 val 0", eval_bin(EX_UFIT, 0, 0), 1);
	check_int("UFIT width 0 val 1", eval_bin(EX_UFIT, 1, 0), 0);
	check_int("UFIT 8-bit 0", eval_bin(EX_UFIT, 0, 8), 1);
	check_int("UFIT 8-bit 255", eval_bin(EX_UFIT, 255, 8), 1);
	check_int("UFIT 8-bit 256", eval_bin(EX_UFIT, 256, 8), 0);
	check_int("UFIT 8-bit -1", eval_bin(EX_UFIT, -1, 8), 0);
	check_int("UFIT 16-bit 65535", eval_bin(EX_UFIT, 65535, 16), 1);
	check_int("UFIT 16-bit 65536", eval_bin(EX_UFIT, 65536, 16), 0);
	check_int("UFIT 64-bit LONG_MAX", eval_bin(EX_UFIT, LONG_MAX, 64), 1);
	check_int("UFIT 64-bit -1", eval_bin(EX_UFIT, -1, 64), 0);
	check_int("UFIT 65-bit LONG_MAX", eval_bin(EX_UFIT, LONG_MAX, 65), 1);
#if LONG_MAX > INT32_MAX
	check_int("UFIT 32-bit 0xFFFFFFFF", eval_bin(EX_UFIT, 0xFFFFFFFFL, 32), 1);
	check_int("UFIT 32-bit 0x100000000", eval_bin(EX_UFIT, 0x100000000L, 32), 0);
#endif

	/* EX_LOWW / EX_HIGHW boundaries including negative and LONG_MIN */
	emlines[0].em_u.em_loper = 0x12345678L;
	enodes[0].ex_operator = EX_LOWW; enodes[0].ex_lnode = 0; enodes[0].ex_rnode = 0;
	check_int("EX_LOWW pos", eval_node(&enodes[0]), 0x5678L);
	enodes[0].ex_operator = EX_HIGHW;
	check_int("EX_HIGHW pos", eval_node(&enodes[0]), 0x1234L);

	emlines[0].em_u.em_loper = -1L;
	enodes[0].ex_operator = EX_LOWW;
	check_int("EX_LOWW -1", eval_node(&enodes[0]), 0xFFFFL);
	enodes[0].ex_operator = EX_HIGHW;
	check_int("EX_HIGHW -1", eval_node(&enodes[0]), -1L);

	emlines[0].em_u.em_loper = -0x10001L;
	enodes[0].ex_operator = EX_LOWW;
	check_int("EX_LOWW -0x10001", eval_node(&enodes[0]), 0xFFFFL);
	enodes[0].ex_operator = EX_HIGHW;
	check_int("EX_HIGHW -0x10001", eval_node(&enodes[0]), -2L);

	emlines[0].em_u.em_loper = (long)INT32_MIN;
	enodes[0].ex_operator = EX_LOWW;
	check_int("EX_LOWW INT32_MIN", eval_node(&enodes[0]), 0L);
	enodes[0].ex_operator = EX_HIGHW;
	check_int("EX_HIGHW INT32_MIN", eval_node(&enodes[0]), -32768L);

	emlines[0].em_u.em_loper = LONG_MIN;
	enodes[0].ex_operator = EX_HIGHW;
	check_int("EX_HIGHW LONG_MIN", eval_node(&enodes[0]), -1L - (LONG_MAX >> 16));

	/* EX_DIVIDE / EX_MOD overflow and zero guards */
	check_int("EX_DIVIDE normal", eval_bin(EX_DIVIDE, -100, 7), -14);
	check_undef("EX_DIVIDE zero", eval_bin(EX_DIVIDE, 1, 0));
	check_undef("EX_DIVIDE LONG_MIN/-1", eval_bin(EX_DIVIDE, LONG_MIN, -1));
	check_int("EX_MOD normal", eval_bin(EX_MOD, -100, 7), -2);
	check_undef("EX_MOD zero", eval_bin(EX_MOD, 1, 0));
	check_int("EX_MOD LONG_MIN%-1", eval_bin(EX_MOD, LONG_MIN, -1), 0);

	/* EX_LSHIFT / EX_RSHIFT bounds and signedness */
	check_int("EX_LSHIFT 1<<3", eval_bin(EX_LSHIFT, 1, 3), 8);
	check_int("EX_LSHIFT -1<<1", eval_bin(EX_LSHIFT, -1, 1), -2);
	check_int("EX_LSHIFT 1<<(bits-1)", eval_bin(EX_LSHIFT, 1, word_bits - 1), LONG_MIN);
	check_undef("EX_LSHIFT neg count", eval_bin(EX_LSHIFT, 1, -1));
	check_undef("EX_LSHIFT >= width", eval_bin(EX_LSHIFT, 1, word_bits));
	check_int("EX_RSHIFT 16>>2", eval_bin(EX_RSHIFT, 16, 2), 4);
	check_int("EX_RSHIFT -16>>2", eval_bin(EX_RSHIFT, -16, 2), -4);
	check_int("EX_RSHIFT -1>>1", eval_bin(EX_RSHIFT, -1, 1), -1);
	check_int("EX_RSHIFT LONG_MIN>>1", eval_bin(EX_RSHIFT, LONG_MIN, 1), -1L - (LONG_MAX >> 1));
	check_undef("EX_RSHIFT neg count", eval_bin(EX_RSHIFT, 1, -1));
	check_undef("EX_RSHIFT >= width", eval_bin(EX_RSHIFT, 1, word_bits));

	/* Wrapping arithmetic without signed overflow UB */
	check_int("EX_PLUS wrap", eval_bin(EX_PLUS, LONG_MAX, 1), LONG_MIN);
	check_int("EX_MINUS wrap", eval_bin(EX_MINUS, LONG_MIN, 1), LONG_MAX);
	check_int("EX_TIMES wrap", eval_bin(EX_TIMES, LONG_MIN, -1), LONG_MIN);
	check_int("EX_UMINUS LONG_MIN", eval_un(EX_UMINUS, LONG_MIN), LONG_MIN);
	check_int("EX_COMP 0", eval_un(EX_COMP, 0), -1L);

	/* tostring cache and boundaries */
	assert(strcmp(tostring(0), "0") == 0);
	assert(strcmp(tostring(-20), "-20") == 0);
	assert(strcmp(tostring(20), "20") == 0);
	assert(strcmp(tostring(-2147483648L), "-2147483648") == 0);
	r = eval_un(EX_TOSTRING, -20);
#ifdef TEST_NCG
	assert(r.e_typ == EV_ADDR && r.e_v.e_addr.ea_off == -20);
#else
	assert(r.e_typ == EV_STR && strcmp(r.e_v.e_str, "-20") == 0);
#endif
	return 0;
}
"""


def test_compute_unit(cc, sanitize):
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter"]
    if sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "tables.h").write_text(STUB_TABLES_H, encoding="utf-8")
        harness = work / "harness.c"
        harness.write_text(HARNESS_C, encoding="utf-8")
        for kind, macro in (("ncg", "-DTEST_NCG"), ("cg", "-DTEST_CG")):
            exe = work / f"test_{kind}"
            cmd = [
                cc, *flags, macro, "-DNORCSID",
                f"-I{work}", f"-I{ROOT / 'h'}", f"-I{ROOT / 'mach/proto' / kind}",
                str(ROOT / "mach/proto" / kind / "compute.c"),
                str(harness),
                "-o", str(exe),
            ]
            if kind == "ncg":
                cmd.append(str(ROOT / "mach/proto/ncg/gencode.c"))
            subprocess.run(cmd, check=True, timeout=60)
            subprocess.run([str(exe)], check=True, timeout=15)
            print(f"{cc} mach/proto/{kind}/compute.c width checks passed")


def test_fillem_staging(staging):
    lib = staging.resolve() / "lib/ack"
    em_encode = lib / "em_encode"
    if not em_encode.is_file():
        raise SystemExit(f"missing {em_encode}")

    em_src = """\
 mes 2,4,4
 exa bigu
 exa bigs
bigu
 con 4294967295U4
bigs
 con -2147483648I4
 exp $f
 pro $f,0
 loc -2147483648
 loc 2147483647
 adi 4
 lae bigs-2147483648
 loi 4
 adi 4
 ret 4
 end 0
"""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        src = work / "edge.e"
        kfile = work / "edge.k"
        src.write_text(em_src, encoding="utf-8")
        subprocess.run([str(em_encode), str(src), str(kfile)], check=True, timeout=15)
        kbytes = kfile.read_bytes()

        # Test all staged 4-byte-word ncg backends we can find.
        tested = 0
        for plat in ("linux386", "linux68k", "linuxarm", "linuxppc"):
            ncg = lib / plat / "ncg"
            if not ncg.is_file():
                continue
            asm = work / f"{plat}.s"
            subprocess.run([str(ncg), str(kfile), str(asm)], check=True, timeout=15)
            text = asm.read_text(encoding="utf-8", errors="replace")
            if "-2147483648" not in text:
                raise SystemExit(f"{plat}/ncg output missing -2147483648 offset/constant")

            # Truncated compact EM after a LOC and partial sp_cst4 operand must fail cleanly (no crash/UB).
            trunc = work / f"{plat}_trunc.k"
            trunc.write_bytes(kbytes[:2] + bytes([69, 246, 1]))
            res = subprocess.run([str(ncg), str(trunc), str(work / f"{plat}_trunc.s")],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
            if res.returncode != 1 or b"unexpected EOF in compact EM" not in res.stderr:
                raise SystemExit(f"{plat}/ncg failed to reject truncated EM cleanly: rc={res.returncode}")
            tested += 1
            print(f"{plat}/ncg compact EM boundary and EOF checks passed")

        if tested == 0:
            print("note: no staged 32-bit ncg binaries found under", lib)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    parser.add_argument("--no-sanitize", action="store_true")
    parser.add_argument("--staging", type=Path)
    args = parser.parse_args()
    test_compute_unit(args.cc, not args.no_sanitize)
    if args.staging:
        test_fillem_staging(args.staging)


if __name__ == "__main__":
    main()
