/*
 * i51 back end: case jumps inline (I51-PLAN M3.19). Included by be.c.
 *
 * "lae .D<n>; csa 2" (or csb 2) jumps through a descriptor in the data
 * the runtime (.csa, .csb in mach/i51/libem/case.s) reads. When that
 * descriptor is a rom of this file that nothing else names, with a
 * default and a few targets that are not the default, the second code
 * path (ra.h, ra_case) instead compares the index with each such value
 * and jumps there: the descriptor is not emitted, and the program needs
 * no case runtime. case_scan decides this for the whole file before any
 * code is emitted, as dispatch drops the descriptor's data.
 *
 * A descriptor of this kind that is too large to inline but has the
 * same single use (case_code) moves to code memory instead: be places
 * it in .text, so the startup code does not copy it to xdata, and the
 * jump passes its code address in DPTR and the index in A (low) and B
 * (high) to .csac or .csbc (libem/case.s), which read it with MOVC.
 *
 * The same for "loe .D<n>" (or "lae .D<n>; loi 2") of a rom that is one code label (the
 * C front end passes the resume address to __setjmp so): the label's
 * address is a constant (ra.h), and the rom goes.
 */

#define CASE_MAX 12 /* targets other than the default, at most */
#define CASE_LAB 2

struct casetab {
	long dlb;
	size_t at;  /* body index of the first item */
	int csb;    /* 0 csa, 1 csb, CASE_LAB a code label */
	int n;      /* items */
};
static struct casetab* casetabs;
static size_t ncasetabs;
static struct casetab* codetabs; /* descriptors in code memory */
static size_t ncodetabs;
static int case_skip; /* dispatch: the items of an inlined descriptor */

static struct casetab* case_find(long dlb)
{
	size_t i;
	for (i = 0; i < ncasetabs; i++)
		if (casetabs[i].dlb == dlb)
			return &casetabs[i];
	return NULL;
}

/* Item i of a descriptor: a constant (*lab = 0) or a label (*lab = 1);
 * 0 if it is neither. A label item 0 (no target) is the constant 0. */
static int case_item(struct casetab* t, int i, long* v, int* lab)
{
	struct e_instr* p = &body[t->at + i];
	if (p->em_type != EM_PSEU || p->em_opcode != ps_rom)
		return 0;
	if (p->em_argtype == ilb_ptyp)
	{
		*v = p->em_ilb;
		*lab = 1;
		return 1;
	}
	if (p->em_argtype == cst_ptyp)
	{
		*v = p->em_cst;
		*lab = 0;
		return 1;
	}
	if ((p->em_argtype == ico_ptyp || p->em_argtype == uco_ptyp) && p->em_size == 2)
	{
		*v = strtol(p->em_string, NULL, 0);
		*lab = 0;
		return 1;
	}
	return 0;
}

/* The value of entry j and its target (-1: the default), or 0 if not
 * representable. */
static int case_entry(struct casetab* t, int j, long* val, long* target)
{
	long v, l;
	int lab, lab2;
	if (t->csb)
	{
		if (!case_item(t, 2 + 2 * j, &v, &lab) || lab
		    || !case_item(t, 3 + 2 * j, &l, &lab2))
			return 0;
	}
	else
	{
		long lower;
		if (!case_item(t, 1, &lower, &lab) || lab || !case_item(t, 3 + j, &l, &lab2))
			return 0;
		v = lower + j;
	}
	*val = v & 0xffff;
	*target = lab2 ? l : (l == 0 ? -1 : -2);
	return *target != -2;
}

/* Entries of the descriptor (csb: the count, csa: the range + 1). */
static long case_count(struct casetab* t)
{
	long v;
	int lab;
	if (!case_item(t, 2 - t->csb, &v, &lab) || lab)
		return -1;
	return t->csb ? v : v + 1;
}

/* Whether descriptor t can be inlined: a default label, a known shape,
 * at most CASE_MAX targets other than the default. */
static int case_ok(struct casetab* t)
{
	long v, dflt, cnt, j, k = 0;
	int lab;
	if (!case_item(t, 0, &dflt, &lab) || !lab)
		return 0;
	if (t->csb == CASE_LAB)
		return t->n == 1;
	cnt = case_count(t);
	if (cnt < 0 || cnt > 256 || (t->csb ? 2 + 2 * cnt : 3 + cnt) != t->n)
		return 0;
	for (j = 0; j < cnt; j++)
	{
		long val, target;
		if (!case_entry(t, (int)j, &val, &target))
			return 0;
		if (target >= 0 && target != dflt)
			k++;
	}
	(void)v;
	return k <= CASE_MAX;
}

/* Whether descriptor t has the shape .csac or .csbc reads: 2-byte
 * items only, as many as its count says. */
static int case_codeok(struct casetab* t)
{
	long v, cnt;
	int lab, i;
	for (i = 0; i < t->n; i++)
		if (!case_item(t, i, &v, &lab))
			return 0;
	cnt = case_count(t);
	return cnt >= 0 && cnt <= 0x7fff && (t->csb ? 2 + 2 * cnt : 3 + cnt) == t->n;
}

/* The next instruction after body[i] that makes code. */
static struct e_instr* case_next(size_t i)
{
	for (i++; i < nbody; i++)
	{
		struct e_instr* q = &body[i];
		if (q->em_type == EM_MNEM && (q->em_opcode == op_lin
		    || q->em_opcode == op_lni || q->em_opcode == op_nop))
			continue;
		return q;
	}
	return NULL;
}

/* Whether body[i] is "lae .D<n>" before a csa or csb 2, or loi 2, or
 * "loe .D<n>" (*csb set: 0, 1 or CASE_LAB). */
static int case_use(size_t i, int* csb)
{
	struct e_instr* p = &body[i];
	struct e_instr* q;
	if (p->em_type == EM_MNEM && p->em_opcode == op_loe && p->em_argtype == nof_ptyp
	    && p->em_off == 0)
	{
		*csb = CASE_LAB; /* lae; loi 2 as em_opt leaves it */
		return 1;
	}
	if (p->em_type != EM_MNEM || p->em_opcode != op_lae || p->em_argtype != nof_ptyp
	    || p->em_off != 0)
		return 0;
	q = case_next(i);
	if (q && q->em_type == EM_MNEM && q->em_opcode == op_loi && q->em_argtype == cst_ptyp
	    && q->em_cst == 2)
	{
		*csb = CASE_LAB;
		return 1;
	}
	if (!q || q->em_type != EM_MNEM || (q->em_opcode != op_csa && q->em_opcode != op_csb)
	    || q->em_argtype != cst_ptyp || q->em_cst != 2)
		return 0;
	*csb = q->em_opcode == op_csb;
	return 1;
}

static void case_scan(void)
{
	size_t i, j;
	const char* e = getenv("I51_CASE");
	const char* ra = getenv("I51_RA");

	if ((e && !atoi(e)) || (ra && !atoi(ra)))
		return;
	/* the descriptors: a lone numeric label, then rom items only */
	for (i = 0; i + 1 < nbody; i++)
	{
		struct casetab t;
		if (body[i].em_type != EM_DEFDLB
		    || (i > 0 && (body[i - 1].em_type == EM_DEFDLB || body[i - 1].em_type == EM_DEFDNAM)))
			continue;
		for (j = i + 1; j < nbody && body[j].em_type == EM_PSEU && body[j].em_opcode == ps_rom; j++)
			;
		if (j == i + 1 || (j < nbody && body[j].em_type == EM_PSEU
		    && (body[j].em_opcode == ps_con || body[j].em_opcode == ps_bss
		    || body[j].em_opcode == ps_hol)))
			continue; /* empty, or more data follows without a label */
		t.dlb = body[i].em_dlb;
		t.at = i + 1;
		t.n = (int)(j - i - 1);
		t.csb = -1;
		casetabs = realloc(casetabs, (ncasetabs + 1) * sizeof *casetabs);
		if (!casetabs)
			fatal("out of memory", NULL);
		casetabs[ncasetabs++] = t;
	}
	/* their uses: a case jump of one kind, nothing else */
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		struct casetab* t;
		int csb;
		if (p->em_argtype != nof_ptyp || !(t = case_find(p->em_dlb)))
			continue;
		if (p->em_type == EM_MNEM && case_use(i, &csb) && (t->csb < 0 || t->csb == csb))
			t->csb = csb;
		else
			t->csb = -2; /* named otherwise */
	}
	if (getenv("I51_CASE_DEBUG"))
		for (i = 0; i < ncasetabs; i++)
			fprintf(stderr, "case .D%ld: kind %d, %d items, ok %d\n", casetabs[i].dlb,
			    casetabs[i].csb, casetabs[i].n, casetabs[i].csb >= 0 && case_ok(&casetabs[i]));
	for (i = j = 0; i < ncasetabs; i++)
		if (casetabs[i].csb >= 0 && case_ok(&casetabs[i]))
			casetabs[j++] = casetabs[i];
		else if ((casetabs[i].csb == 0 || casetabs[i].csb == 1) && case_codeok(&casetabs[i]))
		{
			codetabs = realloc(codetabs, (ncodetabs + 1) * sizeof *codetabs);
			if (!codetabs)
				fatal("out of memory", NULL);
			codetabs[ncodetabs++] = casetabs[i];
		}
	ncasetabs = j;
}

/* Whether data label dlb is a descriptor in code memory. */
static int case_incode(long dlb)
{
	size_t i;
	for (i = 0; i < ncodetabs; i++)
		if (codetabs[i].dlb == dlb)
			return 1;
	return 0;
}

/* Whether lae p starts a case jump through a descriptor in code memory. */
static int case_code(struct e_instr* p)
{
	int csb;
	if (!ncodetabs || p->em_argtype != nof_ptyp || p < body || p >= body + nbody)
		return 0;
	return case_use((size_t)(p - body), &csb) && csb != CASE_LAB && case_incode(p->em_dlb);
}

/* Whether lae p starts an inlined case jump. */
static struct casetab* case_inline(struct e_instr* p)
{
	int csb;
	if (!ncasetabs || p->em_argtype != nof_ptyp || p < body || p >= body + nbody)
		return NULL;
	if (!case_use((size_t)(p - body), &csb))
		return NULL;
	return case_find(p->em_dlb);
}

/* Whether ilb is the default or a target of descriptor t. */
static int case_has(struct casetab* t, long ilb)
{
	long cnt = case_count(t), j, v, target;
	int lab;
	if (case_item(t, 0, &v, &lab) && v == ilb)
		return 1;
	for (j = 0; j < cnt; j++)
		if (case_entry(t, (int)j, &v, &target) && target == ilb)
			return 1;
	return 0;
}

/* The inlined descriptor of the csa or csb at body[i]: its lae before. */
static struct casetab* case_at(size_t i, size_t from)
{
	while (i-- > from)
	{
		struct e_instr* q = &body[i];
		if (q->em_type == EM_MNEM && (q->em_opcode == op_lin
		    || q->em_opcode == op_lni || q->em_opcode == op_nop))
			continue;
		return case_inline(q);
	}
	return NULL;
}

/* Whether label ilb, in the procedure body[from .. to - 1], is the target
 * of an inlined case jump there (not a merge label: ra.h). */
static int case_target(size_t from, size_t to, long ilb)
{
	size_t i;
	for (i = from; i < to; i++)
	{
		struct casetab* t = case_inline(&body[i]);
		if (t && case_has(t, ilb))
			return 1;
	}
	return 0;
}
