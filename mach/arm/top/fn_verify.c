/* Structural and control-flow verifier for the ARM whole-function optimizer.
 *
 * When ACK_ARM_TOP_VERIFY is set (non-empty and not "0"), any violated
 * invariant aborts with a diagnostic naming the pass stage and line index.
 * Otherwise, armfn_verify() returns false so the driver falls back to the
 * original unoptimized assembly lines instead of emitting broken code.
 */
#include "fn_internal.h"

static bool strict_verify(void)
{
	static int cached = -1;

	if (cached < 0) {
		const char *v = getenv("ACK_ARM_TOP_VERIFY");
		cached = (v != NULL && v[0] != '\0' && strcmp(v, "0") != 0) ? 1 : 0;
	}
	return cached != 0;
}

static bool fail(const char *stage, int idx, const char *reason)
{
	if (strict_verify()) {
		char buf[2 * MAXTEXT];

		buf[0] = '\0';
		if (idx >= 0 && idx < armfn_nlines)
			armfn_print(&armfn_line[idx], buf);
		fprintf(stderr, "arm top verify [%s] line %d: %s%s%s\n",
		    stage, idx, reason, buf[0] ? " :: " : "", buf);
		abort();
	}
	return false;
}

bool armfn_verify(const char *stage, bool check_parse)
{
	int hash[1024];
	int *next;
	int i, k;

	if (armfn_nlines < 0 || armfn_nlines > MAXLINES)
		return fail(stage, -1, "line count out of bounds");
	if (armfn_nlines == 0)
		return true;
	if (armfn_line == NULL)
		return fail(stage, -1, "null line buffer with nonzero nlines");

	next = malloc((size_t)armfn_nlines * sizeof *next);
	if (next == NULL) {
		fprintf(stderr, "out of memory\n");
		exit(1);
	}
	for (i = 0; i < 1024; i++)
		hash[i] = -1;

	/* First pass: validate per-line structure, placeholders, re-parseability,
	 * and label uniqueness. */
	for (i = 0; i < armfn_nlines; i++) {
		const struct line *l = &armfn_line[i];
		const char *p;

		if (l->nregs < 0 || l->nregs > MAXREGS) {
			free(next);
			return fail(stage, i, "nregs out of range");
		}
		for (k = 0; k < l->nregs; k++) {
			if (l->reg[k] < 0 || l->reg[k] > PC) {
				free(next);
				return fail(stage, i, "register index out of range");
			}
		}
		/* the processor stores the lowest register at the lowest address */
		if (l->kind == PUSH || l->kind == POP)
			for (k = 2; k < l->nregs; k++)
				if (l->reg[k - 1] >= l->reg[k]) {
					free(next);
					return fail(stage, i, "register list out of order");
				}
		for (p = l->text; *p != '\0'; p++) {
			unsigned char c = (unsigned char)*p;
			if (c >= 1 && c <= MAXREGS && c - 1 >= l->nregs) {
				free(next);
				return fail(stage, i, "register placeholder exceeds nregs");
			}
		}
		if (l->kind == LABEL) {
			unsigned h = 0;
			int j;

			if (l->target[0] == '\0') {
				free(next);
				return fail(stage, i, "empty label target");
			}
			for (p = l->target; *p != '\0'; p++)
				h = h * 31 + (unsigned char)*p;
			h %= 1024;
			for (j = hash[h]; j >= 0; j = next[j]) {
				if (strcmp(armfn_line[j].target, l->target) == 0) {
					free(next);
					return fail(stage, i, "duplicate label definition");
				}
			}
			next[i] = hash[h];
			hash[h] = i;
		} else if (check_parse) {
			char buf[2 * MAXTEXT];
			struct line reparsed;

			armfn_print(l, buf);
			if (!armfn_parse(buf, &reparsed)) {
				free(next);
				return fail(stage, i, "instruction does not re-parse cleanly");
			}
			if (reparsed.kind != l->kind || reparsed.nregs != l->nregs
			    || reparsed.conditional != l->conditional) {
				free(next);
				return fail(stage, i, "instruction metadata disagrees with text");
			}
			if (reparsed.defs != l->defs || reparsed.uses != l->uses) {
				free(next);
				return fail(stage, i, "cached defs/uses masks are stale");
			}
		}
	}

	/* Second pass: validate every branch points to a live matching LABEL. */
	for (i = 0; i < armfn_nlines; i++) {
		const struct line *l = &armfn_line[i];

		if (l->kind != BRANCH)
			continue;
		if (l->target[0] == '\0') {
			free(next);
			return fail(stage, i, "empty branch target");
		}
		if (l->to < 0 || l->to >= armfn_nlines) {
			free(next);
			return fail(stage, i, "branch target index out of range");
		}
		if (armfn_line[l->to].kind != LABEL
		    || strcmp(armfn_line[l->to].target, l->target) != 0) {
			free(next);
			return fail(stage, i, "branch target does not match resolved label");
		}
	}

	/* Third pass: switch table targets must remain defined. */
	if (armfn_tables > 0) {
		for (k = 0; k < armfn_ncases; k++) {
			unsigned h = 0;
			const char *p;
			int j;
			bool found = false;

			for (p = armfn_cases[k]; *p != '\0'; p++)
				h = h * 31 + (unsigned char)*p;
			h %= 1024;
			for (j = hash[h]; j >= 0; j = next[j]) {
				if (strcmp(armfn_line[j].target, armfn_cases[k]) == 0) {
					found = true;
					break;
				}
			}
			if (!found) {
				free(next);
				return fail(stage, -1, "switch table case label was deleted");
			}
		}
	}

	free(next);
	return true;
}
