/*
 * Data items for led's section gc (I51-PLAN M3.28, util/led/ovl.c).
 *
 * led -O cuts the data of a module of be's into items at its data labels
 * (.D<n>, _<name> in .rom, .data, .bss, .idata, .ibss) and deletes the items nothing
 * kept refers to. A reference inside the module is relocated relative to
 * the section, so led sees only the address it lands on, not the label it
 * was written against -- and EM allows `lae L+k` with k outside L's item
 * (a one-past-the-end pointer, an array whose lower bound is not 0, an
 * offset that reaches the next item). So be tells led: for each label of
 * its data that the final assembly addresses outside [L, L + size of its
 * item), it emits
 *
 *     .OGa<i> = L+lo
 *     .OGb<i> = L+hi
 *
 * (lo <= 0 the lowest offset used, hi >= 0 the highest), and led keeps
 * every item that range touches together: one stays, all stay. The
 * absolute name .OGX says the module has this information; led does not
 * cut the data of modules without it (older objects, assembly).
 *
 * Two sources: the EM (data_extents, before be folds anything), where an
 * access has a width -- em_opt merges the loads of adjacent constants into
 * one `lae .5; blm 16` across four labels -- and the text be writes, after
 * the peephole pass (data_groups), so every offset that reaches the
 * assembler is seen too.
 */

struct dgc_lab {
	char* name;
	int sect;     /* 1 .rom, 2 .data, 3 .bss, 5 .idata, 6 .ibss */
	long off, size;
	long lo, hi;  /* offsets used */
	int refd;
	struct dgc_lab* next;  /* in its hash chain */
	struct dgc_lab* after; /* the next label of its section */
};

#define DGC_HASH 1024

/* what the EM accesses: name, lowest and highest byte */
struct dgc_ext {
	char* name;
	long lo, hi;
};
static struct dgc_ext* dgc_ext;
static size_t ndgc_ext, cdgc_ext;
static struct dgc_lab* dgc_tab[DGC_HASH];

static unsigned dgc_hash(const char* s, size_t n)
{
	unsigned h = 5381;
	while (n--)
		h = h * 33 + (unsigned char)*s++;
	return h % DGC_HASH;
}

static struct dgc_lab* dgc_find(const char* s, size_t n)
{
	struct dgc_lab* l;
	for (l = dgc_tab[dgc_hash(s, n)]; l; l = l->next)
		if (strlen(l->name) == n && !strncmp(l->name, s, n))
			return l;
	return NULL;
}

static int dgc_idch(int c)
{
	return isalnum(c) || c == '_' || c == '.';
}

/* The section a ".sect" line names, as led numbers them (0 text, 1..3
 * and 5..6 data, 4 another). */
#define DGC_DATA(k) ((k) >= 1 && (k) <= 6 && (k) != 4)
static int dgc_sect(const char* s)
{
	if (!strncmp(s, ".text", 5))
		return 0;
	if (!strncmp(s, ".rom", 4))
		return 1;
	if (!strncmp(s, ".data", 5))
		return 2;
	if (!strncmp(s, ".bss", 4))
		return 3;
	if (!strncmp(s, ".idata", 6))
		return 5;
	if (!strncmp(s, ".ibss", 5))
		return 6;
	return 4;
}

static void dgc_note(const struct e_instr* p, long lo, long hi)
{
	char buf[256];
	if (p->em_argtype == nof_ptyp)
		snprintf(buf, sizeof buf, ".D%ld", (long)p->em_dlb);
	else
		snprintf(buf, sizeof buf, "%s%s", dpfx(p->em_dnam), p->em_dnam);
	if (lo >= 0 && hi <= 0)
		return; /* (inside any item but an empty one: the asm pass sees it) */
	if (ndgc_ext == cdgc_ext)
	{
		cdgc_ext = cdgc_ext ? 2 * cdgc_ext : 64;
		dgc_ext = realloc(dgc_ext, cdgc_ext * sizeof *dgc_ext);
		if (!dgc_ext)
			fatal("out of memory", NULL);
	}
	dgc_ext[ndgc_ext].name = dup_bytes(buf, strlen(buf));
	dgc_ext[ndgc_ext].lo = lo;
	dgc_ext[ndgc_ext++].hi = hi;
}

/* The next instruction from i on (pseudos such as ina come between). */
static size_t dgc_next(size_t i)
{
	if (i > nbody)
		return nbody;
	while (i < nbody && body[i].em_type != EM_MNEM)
	{
		if (body[i].em_type != EM_PSEU || body[i].em_opcode == ps_pro
		    || body[i].em_opcode == ps_end)
			return nbody;
		i++;
	}
	return i;
}

static int dgc_op(size_t j, int op)
{
	return j < nbody && body[j].em_opcode == op && body[j].em_argtype == cst_ptyp;
}

/* The bytes each EM access of a data label reaches. */
static void data_extents(void)
{
	size_t i, j;
	for (i = 0; i < nbody; i++)
	{
		const struct e_instr* p = &body[i];
		long off, w = 1;
		if (p->em_type != EM_MNEM || (p->em_argtype != nof_ptyp && p->em_argtype != sof_ptyp))
			continue;
		off = (long)p->em_off;
		switch (p->em_opcode)
		{
			case op_loe: case op_ste: case op_ine: case op_dee: case op_zre:
				w = 2;
				break;
			case op_lde: case op_sde:
				w = 4;
				break;
			case op_lae:
				for (j = dgc_next(i + 1); dgc_op(j, op_adp); j = dgc_next(j + 1))
					off += (long)body[j].em_cst;
				if (j < nbody && !dgc_op(j, op_blm) && (body[j].em_opcode == op_lae
				    || body[j].em_opcode == op_lal || body[j].em_opcode == op_lol
				    || body[j].em_opcode == op_loe || body[j].em_opcode == op_lil)
				    && dgc_op(dgc_next(j + 1), op_blm))
					j = dgc_next(j + 1); /* (lae a; lal b; blm n) */
				if (dgc_op(j, op_loc) && dgc_next(j + 1) < nbody
				    && (body[dgc_next(j + 1)].em_opcode == op_bls
				        || body[dgc_next(j + 1)].em_opcode == op_los
				        || body[dgc_next(j + 1)].em_opcode == op_sts))
					w = (long)body[j].em_cst; /* (loc n; bls) */
				else if (dgc_op(j, op_loi) || dgc_op(j, op_sti) || dgc_op(j, op_blm))
					w = (long)body[j].em_cst;
				else if (dgc_op(j, op_lof) || dgc_op(j, op_stf))
				{
					off += (long)body[j].em_cst;
					w = 2;
				}
				else if (dgc_op(j, op_ldf) || dgc_op(j, op_sdf))
				{
					off += (long)body[j].em_cst;
					w = 4;
				}
				break;
		}
		dgc_note(p, off, off + (w > 0 ? w : 1) - 1);
	}
}

static void data_groups(const char* text)
{
	struct dgc_lab *head[7] = { NULL }, *tail[7] = { NULL }, *l, *m;
	long cur[7] = { 0 };
	int unknown = 0, sect, pass, groups = 0, k;
	const char* s;

	/* pass 0: the labels and the sizes of their items; pass 1: the uses */
	for (pass = 0; pass < 2; pass++)
	{
		sect = 0;
		for (s = text; *s;)
		{
			const char* e = strchr(s, '\n');
			const char* t;
			size_t n = e ? (size_t)(e - s) : strlen(s);
			if (!strncmp(s, ".sect ", 6))
				sect = dgc_sect(s + 6);
			else if (n > 1 && s[n - 1] == ':' && !isspace((unsigned char)s[0]))
			{
				/* a label */
				if (pass == 0 && DGC_DATA(sect) && !dgc_find(s, n - 1))
				{
					unsigned h = dgc_hash(s, n - 1);
					l = calloc(1, sizeof *l);
					if (!l || !(l->name = malloc(n)))
						fatal("out of memory", NULL);
					memcpy(l->name, s, n - 1);
					l->name[n - 1] = 0;
					l->sect = sect;
					l->off = cur[sect];
					l->next = dgc_tab[h];
					dgc_tab[h] = l;
					if (tail[sect])
						tail[sect]->after = l;
					else
						head[sect] = l;
					tail[sect] = l;
				}
			}
			else if (pass == 0)
			{
				for (t = s; t < s + n && isspace((unsigned char)*t); t++)
					;
				if (!DGC_DATA(sect) || t == s + n || !strncmp(t, ".define", 7))
					;
				else if (!strncmp(t, ".data1", 6) || !strncmp(t, ".data2", 6)
				    || !strncmp(t, ".data4", 6))
				{
					long c = 1;
					const char* x;
					for (x = t; x < s + n; x++)
						c += *x == ',';
					cur[sect] += c * (t[5] - '0');
				}
				else if (!strncmp(t, ".space", 6))
					cur[sect] += strtol(t + 6, NULL, 0);
				else
					unknown = 1; /* (an item whose size is not known) */
			}
			else
			{
				/* pass 1: label+k, label-k */
				for (t = s; t < s + n;)
				{
					const char* b = t;
					long off = 0;
					if (!(isalpha((unsigned char)*t) || *t == '_' || *t == '.')
					    || (t > s && dgc_idch((unsigned char)t[-1])))
					{
						t++;
						continue;
					}
					while (t < s + n && dgc_idch((unsigned char)*t))
						t++;
					if (!(l = dgc_find(b, (size_t)(t - b))))
						continue;
					while (t + 1 < s + n && (*t == '+' || *t == '-')
					    && isdigit((unsigned char)t[1]))
					{
						char* x;
						long v = strtol(t + 1, &x, 0);
						off += *t == '-' ? -v : v;
						t = x;
					}
					if (codewin && l->sect == 1 && off >= 32768)
						off -= 32768; /* the code window's bias (dlb_bias) */
					if (off < l->lo)
						l->lo = off; /* (lo <= 0 <= hi) */
					if (off > l->hi)
						l->hi = off;
					l->refd = 1;
				}
			}
			if (!e)
				break;
			s = e + 1;
		}
		/* what the EM accesses */
		for (k = 0; pass == 0 && k < (int)ndgc_ext; k++)
			if ((l = dgc_find(dgc_ext[k].name, strlen(dgc_ext[k].name))))
			{
				if (dgc_ext[k].lo < l->lo)
					l->lo = dgc_ext[k].lo;
				if (dgc_ext[k].hi > l->hi)
					l->hi = dgc_ext[k].hi;
				l->refd = 1;
			}
		/* sizes: up to the next label at a higher offset, or the end */
		for (k = 1; pass == 0 && k <= 6; k++)
			for (l = head[k]; l; l = l->after)
			{
				for (m = l->after; m && m->off == l->off; m = m->after)
					;
				l->size = (m ? m->off : cur[k]) - l->off;
			}
	}
	for (k = 1; k <= 6; k++)
		for (l = head[k]; l; l = l->after)
			if (l->refd && (l->lo < 0 || l->hi >= l->size || (unknown && l->hi > 0)))
			{
				groups++;
				emitf(".OGa%d = %s%+ld\n.OGb%d = %s%+ld\n", groups, l->name, l->lo,
				    groups, l->name, l->hi);
			}
	emitf(".OGX = 1\n");
}
