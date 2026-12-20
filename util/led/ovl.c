/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

/*
 * Static frames for mach/i51/be (I51-PLAN M3.13, mach/i51/README
 * section 4, mach/i51/be/ovl.h).
 *
 * be emits a procedure that needs a frame twice: a static variant, whose
 * locals live at fixed addresses, and the usual frame variant, between
 * the local labels .OS_<p> .OF_<p> .OE_<p>. A module of such code is
 * cut into units of the call graph at its .OU<n> labels (procedures and
 * thunks); any other module is one unit.
 *
 * Pass 0 (ovl_pass0, with -O) reads the program before pass 1, choosing
 * the archive members as pass 1 will (a superset: pass 1 drops the
 * references of the variants it deletes), and builds the call graph: an
 * LCALL, LJMP (to another unit) or ACALL whose target lies in a unit is
 * an edge; any other reference to a unit's entry, from code or data,
 * takes its address. Calls through pointers are not seen, so every unit
 * that is not be's (the runtime, assembly) may call every unit whose
 * address is taken, through a node IND -- unless it is only RET and
 * RETI (libem's default interrupt vectors). Roots: the unit with .start and
 * main (whose call from __m_a_i_n is not an edge) for the program, the
 * units .vec_<name> names for the interrupt handlers, which do not nest.
 *
 * A procedure may keep its static variant if it is in no cycle (a
 * strongly connected component of one unit without a self-call), cannot
 * reach a coroutine switch (which copies the EM stack, see switches) and
 * is reached from the program or from the interrupts but not both (what no
 * root reaches never runs, and counts as the program's). Of those, the
 * ones whose variants make the smaller image keep it (choose), if their
 * blocks fit. Every other one gets its frame variant, as does every
 * procedure when there is no -O (led -r, other links). Blocks: in the
 * DAG of components, a static procedure's block starts where those of
 * all static procedures that can be below it on the stack end (the
 * longest path); the interrupts' blocks follow the program's. xdata
 * blocks are the first bytes of bss, idata blocks the bytes from the
 * -O base, where the idata section then starts. -v tells each
 * procedure's frame and why.
 *
 * Pass 1 (ovl_rewrite) edits each module as it reads it, before its
 * names are entered: it deletes the variant not kept and the thunks
 * only it called (bytes, the relocations there, the names there; later
 * names, relocation addresses and section-relative addends move down,
 * and an addend into the deleted variant -- a case table, data both
 * variants share -- goes to the same label in the one kept), patches
 * references to the idata block (.Oi_<p>, RELO1) with the address,
 * makes .Ox_<p> a local label in bss at the block, and drops references
 * nothing makes any more. The rest of led then sees a module as if be
 * had emitted one variant. This needs the modules in core.
 */

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "arch.h"
#include "out.h"
#include "ranlib.h"
#include "object.h"
#include "const.h"
#include "memory.h"
#include "orig.h"
#include "scan.h"
#include "error.h"
#include "ovl.h"


#define TEXT 0 /* sections (mach/i51/be) */
#define ROM 1
#define BSS 3
#define DSECT(s) (((s) >= ROM && (s) <= BSS) || (s) == IDATA || (s) == IBSS) /* data gc */
#define IDATA 5
#define IBSS 6

long ovl_xsize;  /* xdata bytes of the static blocks (start of bss) */
long ovl_isize;  /* idata bytes (from ovl_ibase) */
long ovl_ibase = -1;
long ovl_pos = -1; /* archive position of the module pass 1 reads */

static long ilimit, xlimit, xbase;
static int nogc; /* -k: keep the procedures nothing reaches */
extern int Verbose; /* -v */

/* ------------------------------------------------------------ pass 0 */

struct omod {
	char* file;
	long pos;
	struct outhead h;
	struct outsect* s;
	char** emit;
	struct outrelo* r;
	struct outname* n; /* on_mptr: the string, or NULL */
	int be;            /* has .OU units */
	long* us;          /* unit starts (be), sorted */
	int nu, u0;        /* units, the first's index */
	int opaque;        /* a reference into its text led cannot follow:
	                    * every unit stays (gc) */
	int dead;          /* has units or data items no root reaches (gc) */
	/* data gc (M3.28): be's .OGX says the module has its groups */
	int dgc;
	int dopaque;       /* a reference into its data led cannot follow */
	long* ds[IBSS + 1]; /* item starts per data section, sorted */
	int dn[IBSS + 1], d0[IBSS + 1]; /* items, the first's index in units */
};

struct unit {
	int m;
	long start, end;
	int asm_;            /* not be's: may call any address taken */
	int taken;           /* its address is taken */
	int mainroot, isrroot;
	int* out;            /* edges */
	int nout, cout;
	int self;            /* calls itself */
	/* a procedure with two variants */
	char* name;
	long os, of, oe, xs, is;
	long rs, ror;        /* .R6_<p> in the static variant, .OR_<p> (M3.24) */
	int keep;            /* the static variant */
	int thunk;           /* a thunk of be's: its index + 1 */
	long xoff, ioff;
	/* graph */
	int scc, idx, low, onstack, reach; /* reach: 1 program, 2 interrupts */
	int sw;              /* reaches a coroutine switch */
	/* gc: every reference, not only calls */
	int* ref;
	int nref, cref;
	int root;            /* referenced from data or from outside a unit */
	int live;            /* a root reaches it: it stays */
	/* a data item (units[nunits...]): its section, its group (one
	 * stays, all stay) as a ring */
	int dsect, gpar, gnext;
};

static struct omod* mods;
static int nmods;
static struct unit* units;
static int nunits, ind = -1; /* IND: calls through pointers */
static int nitems;           /* data items: units[nunits + i] */

struct gsym {
	char* name;
	int m, defined, sect;
	long valu;
	long comm; /* a common: its largest size, in section sect */
	int ref;   /* text that a relocation reaches (an entry in use) */
	int uroot; /* named by -u */
	int gone;  /* gc deletes the code it names */
	int kref;  /* a relocation in kept code or data names it */
	int named;           /* a module read (or -u) names it */
	int offers;          /* archive members (ranlib) that define it */
	const char* ofile;   /* the last one: its archive and position */
	long opos;
};
static int refs_known; /* pass 0 ran: gsym.ref is complete */
static int refs_known_early; /* the edges are read: gsym.ref is complete */
static struct gsym* gtab;
static size_t gcap, gcount;

static void* xalloc(size_t n)
{
	void* p = calloc(1, n ? n : 1);
	if (!p)
		fatal("overlay: out of memory");
	return p;
}

static unsigned long shash(const char* s)
{
	unsigned long h = 5381;
	while (*s)
		h = h * 33 + (unsigned char)*s++;
	return h;
}

static struct gsym* glook(const char* name, int add)
{
	size_t i;
	if (gcount * 2 >= gcap)
	{
		struct gsym* old = gtab;
		size_t oc = gcap, j;
		gcap = gcap ? 2 * gcap : 1024;
		gtab = xalloc(gcap * sizeof *gtab);
		gcount = 0;
		for (j = 0; j < oc; j++)
			if (old[j].name)
			{
				for (i = shash(old[j].name) % gcap; gtab[i].name; i = (i + 1) % gcap)
					;
				gtab[i] = old[j];
				gcount++;
			}
		free(old);
	}
	for (i = shash(name) % gcap; gtab[i].name; i = (i + 1) % gcap)
		if (!strcmp(gtab[i].name, name))
			return add || gtab[i].named ? &gtab[i] : NULL; /* (only offered: unknown) */
	if (!add)
		return NULL;
	gtab[i].name = strdup(name);
	gtab[i].m = -1;
	gcount++;
	return &gtab[i];
}

/* Read the module at the file's position; enter its global names as
 * led's getexternal does. */
static void read_mod(FILE* f, const char* file, long pos)
{
	struct omod* o;
	int i;
	long charoff;
	char* chars;

	mods = realloc(mods, (nmods + 1) * sizeof *mods);
	if (!mods)
		fatal("overlay: out of memory");
	o = &mods[nmods];
	memset(o, 0, sizeof *o);
	o->file = strdup(file);
	o->pos = pos;
	if (!rd_fdopen(f))
		fatal("overlay: cannot read %s", file);
	rd_ohead(&o->h);
	if (BADMAGIC(o->h))
		fatal("overlay: %s: not an object", file);
	o->s = xalloc(o->h.oh_nsect * sizeof *o->s);
	rd_sect(o->s, o->h.oh_nsect);
	o->emit = xalloc(o->h.oh_nsect * sizeof *o->emit);
	for (i = 0; i < o->h.oh_nsect; i++)
	{
		o->emit[i] = xalloc(o->s[i].os_flen);
		rd_outsect(i);
		rd_emit(o->emit[i], o->s[i].os_flen);
	}
	o->r = xalloc(o->h.oh_nrelo * sizeof *o->r);
	rd_relo(o->r, o->h.oh_nrelo);
	o->n = xalloc(o->h.oh_nname * sizeof *o->n);
	rd_name(o->n, o->h.oh_nname);
	chars = xalloc(o->h.oh_nchar + 1);
	rd_string(chars, o->h.oh_nchar);
	charoff = OFF_CHAR(o->h);
	for (i = 0; i < o->h.oh_nname; i++)
	{
		struct outname* n = &o->n[i];
		if (n->on_foff >= charoff && n->on_foff < charoff + (long)o->h.oh_nchar)
			n->on_mptr = chars + (n->on_foff - charoff);
		else
			n->on_mptr = NULL;
		if (n->on_mptr && (n->on_type & S_EXT) && (n->on_type & S_TYP) != S_CRS)
		{
			struct gsym* g = glook(n->on_mptr, 1);
			g->named = 1;
			if ((n->on_type & S_COM) && (long)n->on_valu > g->comm)
			{
				g->comm = n->on_valu;
				g->sect = (n->on_type & S_TYP) - S_MIN;
			}
			if ((n->on_type & S_TYP) != S_UND && !g->defined)
			{
				g->defined = 1;
				g->m = nmods;
				g->sect = (n->on_type & S_TYP) - S_MIN;
				g->valu = n->on_valu;
			}
		}
	}
	nmods++;
}

static int undefined(const char* s)
{
	struct gsym* g = glook(s, 0);
	return g && g->named && !g->defined;
}

/* An archive: the members that define what is undefined, until none. */
static void read_arch(FILE* f, const char* file)
{
	struct ar_hdr hdr;
	long nran, nchar, i;
	struct ranlib* ran;
	char* str;
	bool resolved;

	rd_arhdr(f, &hdr);
	if (strcmp(hdr.ar_name, SYMDEF))
		fatal("%s: no table of contents", file);
	nran = rd_int4(f);
	ran = xalloc(nran * sizeof *ran);
	rd_ranlib(f, ran, nran);
	nchar = rd_int4(f);
	str = xalloc(nchar + 1);
	rd_bytes(f, str, nchar);
	for (i = 0; i < nran; i++)
	{
		struct gsym* g;
		if (ran[i].ran_off < 0 || ran[i].ran_off >= nchar)
			continue;
		g = glook(str + ran[i].ran_off, 1);
		if (!g->ofile || strcmp(g->ofile, file) || g->opos != ran[i].ran_pos)
		{
			g->offers++;
			g->ofile = strdup(file);
			g->opos = ran[i].ran_pos;
		}
	}
	do
	{
		resolved = false;
		for (i = 0; i < nran; i++)
		{
			long pos = ran[i].ran_pos;
			if (ran[i].ran_off < 0 || ran[i].ran_off >= nchar || !undefined(str + ran[i].ran_off))
				continue;
			if (fseek(f, pos, SEEK_SET) != 0)
				fatal("%s: cannot seek to offset %ld", file, pos);
			rd_arhdr(f, &hdr);
			read_mod(f, file, pos);
			resolved = true;
			while (i + 1 < nran && ran[i + 1].ran_pos == pos)
				i++;
		}
	} while (resolved);
	free(ran);
	free(str);
}

static long getnum(const char** s)
{
	char* e;
	long v = strtol(*s, &e, 0);
	*s = e;
	return v;
}

static const char* nm(struct omod* o, int i)
{
	return i < o->h.oh_nname && o->n[i].on_mptr ? o->n[i].on_mptr : "";
}

static int cmp_long(const void* a, const void* b)
{
	long x = *(const long*)a, y = *(const long*)b;
	return x < y ? -1 : x > y;
}

/* The unit holding text offset off of module m, or -1. */
static int unit_at(int m, long off)
{
	struct omod* o = &mods[m];
	int lo = 0, hi = o->nu - 1;
	if (!o->nu)
		return -1;
	if (!o->be)
		return off >= 0 && off < (long)o->s[TEXT].os_size ? o->u0 : -1;
	if (off < o->us[0])
		return -1;
	while (lo < hi)
	{
		int mid = (lo + hi + 1) / 2;
		if (o->us[mid] <= off)
			lo = mid;
		else
			hi = mid - 1;
	}
	return o->u0 + lo;
}

/* The data item holding offset off of section sect (ROM..BSS) of module
 * m (an index into units), -1 if none (data before the first label, or a
 * module whose data is not cut), -2 if off is outside the section. The
 * end of the section counts as its last item's. */
static int item_at(int m, int sect, long off)
{
	struct omod* o = &mods[m];
	int lo = 0, hi = o->dn[sect] - 1;
	if (!o->dgc || !o->dn[sect] || off < o->ds[sect][0])
		return off < 0 ? -2 : -1;
	if (off > (long)o->s[sect].os_size)
		return -2;
	while (lo < hi)
	{
		int mid = (lo + hi + 1) / 2;
		if (o->ds[sect][mid] <= off)
			lo = mid;
		else
			hi = mid - 1;
	}
	return nunits + o->d0[sect] + lo;
}

static int gfind(int d)
{
	while (units[d].gpar != d)
		d = units[d].gpar = units[units[d].gpar].gpar;
	return d;
}

/*
 * Data gc (I51-PLAN M3.28): the data of a module of be's that has its
 * .OGX is cut into items at its labels (mach/i51/be/dgc.h); each item is
 * a node like a unit, and be's .OGa<i>/.OGb<i> pairs (a label addressed
 * outside its item) join the items such a range touches into a group.
 */
static void build_items(void)
{
	int m, i, k, d;
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		for (i = 0; o->be && i < o->h.oh_nname; i++)
			if ((o->n[i].on_type & S_TYP) == S_ABS && !strcmp(nm(o, i), ".OGX"))
				o->dgc = 1;
		if (o->h.oh_nsect <= IBSS)
			o->dgc = 0;
		if (!o->dgc)
			continue;
		for (k = ROM; k <= IBSS; k++)
		{
			int n = 0;
			if (!DSECT(k))
				continue;
			o->ds[k] = xalloc((o->h.oh_nname + 1) * sizeof(long));
			for (i = 0; i < o->h.oh_nname; i++)
			{
				const char* t = nm(o, i);
				if ((o->n[i].on_type & S_TYP) == S_MIN + k && !(o->n[i].on_type & S_SCT)
				    && t[0] && strncmp(t, ".O", 2)
				    && (long)o->n[i].on_valu < (long)o->s[k].os_size)
					o->ds[k][n++] = o->n[i].on_valu;
			}
			qsort(o->ds[k], n, sizeof(long), cmp_long);
			for (i = 0; i < n; i++)
				if (!o->dn[k] || o->ds[k][o->dn[k] - 1] != o->ds[k][i])
					o->ds[k][o->dn[k]++] = o->ds[k][i];
			o->d0[k] = nitems;
			nitems += o->dn[k];
		}
	}
	units = realloc(units, (nunits + nitems + 1) * sizeof *units);
	if (!units)
		fatal("overlay: out of memory");
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		for (k = ROM; o->dgc && k <= IBSS; k++)
			for (i = 0; i < o->dn[k]; i++)
			{
				struct unit* u = &units[d = nunits + o->d0[k] + i];
				memset(u, 0, sizeof *u);
				u->m = m;
				u->dsect = k;
				u->start = o->ds[k][i];
				u->end = i + 1 < o->dn[k] ? o->ds[k][i + 1] : (long)o->s[k].os_size;
				u->os = -1;
				u->gpar = u->gnext = d;
			}
	}
	/* the groups */
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		for (i = 0; o->dgc && i < o->h.oh_nname; i++)
		{
			const char* t = nm(o, i);
			long lo, hi;
			int a, b, j;
			k = (o->n[i].on_type & S_TYP) - S_MIN;
			if (strncmp(t, ".OGa", 4) || !DSECT(k) || (o->n[i].on_type & S_SCT))
				continue;
			for (j = 0; j < o->h.oh_nname; j++)
				if (!strncmp(nm(o, j), ".OGb", 4) && !strcmp(nm(o, j) + 4, t + 4))
					break;
			if (j == o->h.oh_nname || (o->n[j].on_type & S_TYP) != o->n[i].on_type)
				fatal("overlay: %s: bad data group %s", o->file, t);
			lo = (long)(int32_t)o->n[i].on_valu;
			hi = (long)(int32_t)o->n[j].on_valu;
			if (!o->dn[k] || hi < o->ds[k][0])
				continue; /* (only data no item holds) */
			if (lo < o->ds[k][0])
				lo = o->ds[k][0];
			if (hi > (long)o->s[k].os_size)
				hi = o->s[k].os_size;
			a = item_at(m, k, lo);
			b = item_at(m, k, hi);
			for (; a >= 0 && a < b; a++)
			{
				int x = gfind(a), y = gfind(a + 1);
				if (x != y)
					units[y].gpar = x;
			}
		}
	}
	for (d = nunits; d < nunits + nitems; d++)
	{
		int r = gfind(d);
		if (r != d)
		{
			units[d].gnext = units[r].gnext;
			units[r].gnext = d;
		}
	}
}

static void add_edge(int a, int b)
{
	struct unit* u = &units[a];
	int i;
	for (i = 0; i < u->nout; i++)
		if (u->out[i] == b)
			return;
	if (u->nout == u->cout)
	{
		u->cout = u->cout ? 2 * u->cout : 4;
		u->out = realloc(u->out, u->cout * sizeof *u->out);
		if (!u->out)
			fatal("overlay: out of memory");
	}
	u->out[u->nout++] = b;
}

/* gc: unit a refers to unit b (a < 0: data, or code outside a unit) */
static void add_ref(int a, int b)
{
	struct unit* u;
	if (a < 0)
	{
		units[b].root = 1;
		return;
	}
	if (a == b)
		return;
	u = &units[a];
	if (u->nref == u->cref)
	{
		u->cref = u->cref ? 2 * u->cref : 4;
		u->ref = realloc(u->ref, u->cref * sizeof *u->ref);
		if (!u->ref)
			fatal("overlay: out of memory");
	}
	u->ref[u->nref++] = b;
}


static long read2(const unsigned char* p, int type)
{
	return type & RELBR ? p[0] << 8 | p[1] : p[1] << 8 | p[0];
}

/* Whether text offset off of module m is a procedure's entry: the start
 * of a unit, or a name that is not a local label of be's. */
static int entry(int m, long off)
{
	struct omod* o = &mods[m];
	int i, u = unit_at(m, off);
	if (u >= 0 && units[u].start == off)
		return 1;
	for (i = 0; i < o->h.oh_nname; i++)
	{
		struct outname* n = &o->n[i];
		const char* s = n->on_mptr;
		if ((n->on_type & S_TYP) != S_MIN + TEXT || (n->on_type & S_SCT) || !s
		    || n->on_valu != off)
			continue;
		if (s[0] == '_' || ((n->on_type & S_EXT) && strncmp(s, ".O", 2)))
			return 1;
	}
	return 0;
}

static void build_units(void)
{
	int m, i;
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		o->u0 = nunits;
		for (i = 0; i < o->h.oh_nname; i++)
			if ((o->n[i].on_type & S_TYP) == S_MIN + TEXT && !strncmp(nm(o, i), ".OU", 3))
				o->be = 1;
		if (o->be)
		{
			o->us = xalloc(o->h.oh_nname * sizeof *o->us);
			for (i = 0; i < o->h.oh_nname; i++)
				if ((o->n[i].on_type & S_TYP) == S_MIN + TEXT && !strncmp(nm(o, i), ".OU", 3))
					o->us[o->nu++] = o->n[i].on_valu;
			qsort(o->us, o->nu, sizeof *o->us, cmp_long);
		}
		else if (o->h.oh_nsect > TEXT && o->s[TEXT].os_size)
			o->nu = 1;
		units = realloc(units, (nunits + o->nu + 1) * sizeof *units);
		if (!units)
			fatal("overlay: out of memory");
		for (i = 0; i < o->nu; i++)
		{
			struct unit* u = &units[nunits++];
			memset(u, 0, sizeof *u);
			u->m = m;
			u->asm_ = !o->be;
			u->start = o->be ? o->us[i] : 0;
			u->end = o->be && i + 1 < o->nu ? o->us[i + 1] : (long)o->s[TEXT].os_size;
			u->os = -1;
		}
		/* the procedures with two variants */
		for (i = 0; i < o->h.oh_nname; i++)
		{
			const char* s = nm(o, i);
			int k, u;
			if (strncmp(s, ".OS_", 4) || (o->n[i].on_type & S_TYP) != S_MIN + TEXT)
				continue;
			u = unit_at(m, o->n[i].on_valu);
			if (u < 0)
				fatal("overlay: %s: %s outside a unit", o->file, s);
			units[u].name = strdup(s + 4);
			units[u].os = o->n[i].on_valu;
			units[u].of = units[u].oe = units[u].rs = units[u].ror = -1;
			for (k = 0; k < o->h.oh_nname; k++)
			{
				const char* t = nm(o, k);
				if (!strncmp(t, ".R6_", 4) && !strcmp(t + 4, s + 4))
					units[u].rs = o->n[k].on_valu;
				if (strncmp(t, ".O", 2) || strcmp(t + 4, s + 4) || t[3] != '_')
					continue;
				if (t[2] == 'R')
					units[u].ror = o->n[k].on_valu;
				switch (t[2])
				{
					case 'F': units[u].of = o->n[k].on_valu; break;
					case 'E': units[u].oe = o->n[k].on_valu; break;
					case 'X': units[u].xs = o->n[k].on_valu; break;
					case 'I': units[u].is = o->n[k].on_valu; break;
				}
			}
			if (units[u].of < units[u].os || units[u].oe < units[u].of)
				fatal("overlay: %s: bad variants of %s", o->file, s + 4);
		}
	}
	/* IND */
	ind = nunits++;
	memset(&units[ind], 0, sizeof units[ind]);
	units[ind].m = -1;
	units[ind].os = -1;
}

/* The global names of module m at text offset off are in use (M3.24:
 * be's entries _<p>, .R2_<p>, .R4_<p> and .R6_<p>, which pass 1 may drop when unused). */
static void mark_entry(int m, long off)
{
	struct omod* o = &mods[m];
	int i;
	for (i = 0; i < (int)o->h.oh_nname; i++)
	{
		struct outname* n = &o->n[i];
		struct gsym* g;
		if ((n->on_type & S_EXT) && (n->on_type & S_TYP) == S_MIN + TEXT
		    && !(n->on_type & S_SCT) && n->on_valu == off && n->on_mptr
		    && (g = glook(n->on_mptr, 0)))
			g->ref = 1;
	}
}

/* Whether unit u is only RET and RETI (libem's default .vec_<name>):
 * it calls nothing, not even through a pointer. */
static int returns(int u)
{
	struct omod* o = &mods[units[u].m];
	long i;
	for (i = units[u].start; i < units[u].end; i++)
		if (i >= (long)o->s[TEXT].os_flen || ((unsigned char)o->emit[TEXT][i] != 0x22
		    && (unsigned char)o->emit[TEXT][i] != 0x32))
			return 0;
	return 1;
}

static void build_edges(void)
{
	int m, i, u;
	int head = -1; /* the module with __m_a_i_n: its call of main is the root */
	struct gsym* g;

	if ((g = glook("__m_a_i_n", 0)) && g->defined)
		head = g->m;
	if ((g = glook(".start", 0)) && g->defined && g->sect == TEXT && (u = unit_at(g->m, g->valu)) >= 0)
		units[u].mainroot = 1;
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		for (i = 0; i < o->h.oh_nrelo; i++)
		{
			struct outrelo* r = &o->r[i];
			int sect = r->or_sect - S_MIN, tm = m, tsect, su, tu, call = 0;
			long toff, addr = r->or_addr;
			struct outname* n;
			const char* s;
			unsigned char* at;

			if (r->or_nami >= o->h.oh_nname || sect < 0 || sect >= o->h.oh_nsect
			    || addr < 0 || addr >= (long)o->s[sect].os_flen)
				continue;
			at = (unsigned char*)o->emit[sect] + addr;
			n = &o->n[r->or_nami];
			s = n->on_mptr ? n->on_mptr : "";
			if (n->on_type & S_SCT)
			{
				/* section-relative: the target is in the bytes */
				tsect = (n->on_type & S_TYP) - S_MIN;
				if ((r->or_type & RELSZ) == RELO2 && addr + 2 <= (long)o->s[sect].os_flen)
					toff = read2(at, r->or_type);
				else if ((r->or_type & RELSZ) == RELO8051A)
					toff = (((at[0] >> 5) & 7) << 8 | at[1]) | ((addr + 2) & ~0x7ffL);
				else if ((r->or_type & RELSZ) == RELO1 && (tsect == IDATA || tsect == IBSS))
					toff = at[0]; /* (a direct address: idata is below 256) */
				else
				{
					if (tsect == TEXT)
						o->opaque = 1; /* (gc: where to, is not known) */
					else if (DSECT(tsect))
						o->dopaque = 1;
					continue;
				}
			}
			else if ((n->on_type & S_TYP) == S_UND || (n->on_type & S_EXT))
			{
				if (!strncmp(s, ".vec_", 5) || !strcmp(s, ".start"))
				{
					/* the vectors: roots, not calls */
					if ((g = glook(s, 0)) && g->defined && g->sect == TEXT
					    && (tu = unit_at(g->m, g->valu)) >= 0 && s[1] == 'v')
						units[tu].isrroot = 1;
					continue;
				}
				g = glook(s, 0);
				if (!g || !g->defined)
					continue;
				tm = g->m;
				tsect = g->sect;
				toff = g->valu;
				if (m == head && !strcmp(s, "_main"))
				{
					if (tsect == TEXT && (tu = unit_at(tm, toff)) >= 0)
						units[tu].mainroot = 1;
					continue;
				}
			}
			else if ((n->on_type & S_TYP) >= S_MIN && (n->on_type & S_TYP) != S_CRS)
			{
				tsect = (n->on_type & S_TYP) - S_MIN;
				toff = n->on_valu;
			}
			else
				continue;
			if (tsect == TEXT)
				mark_entry(tm, toff);
			su = sect == TEXT ? unit_at(m, addr) : DSECT(sect) ? item_at(m, sect, addr) : -1;
			if (su < -1)
				su = -1;
			if (DSECT(tsect) && tm < nmods && mods[tm].dgc)
			{
				/* data gc: the items the reference may reach */
				long lo = toff, hi = toff;
				int a, b;
				if (!(n->on_type & S_SCT))
				{
					/* a name: the addend is in the bytes */
					if ((r->or_type & RELSZ) == RELO1 && (tsect == IDATA || tsect == IBSS))
						hi = toff + at[0];
					else if ((r->or_type & RELSZ) != RELO2 || addr + 2 > (long)o->s[sect].os_flen)
					{
						mods[tm].dopaque = 1;
						continue;
					}
					else
						hi = toff + (long)(int16_t)read2(at, r->or_type);
					if (hi < lo)
						lo = hi, hi = toff;
				}
				else if (tsect == ROM && toff >= 0x8000)
					lo = hi = toff - 0x8000; /* the code window's bias */
				a = item_at(tm, tsect, lo);
				b = item_at(tm, tsect, hi);
				if (a == -2 || b == -2)
				{
					mods[tm].dopaque = 1;
					continue;
				}
				if (a == -1)
					a = b;
				for (; a >= 0 && a <= b; a++)
					add_ref(su, a);
				continue;
			}
			if (tsect != TEXT || (tu = unit_at(tm, toff)) < 0)
				continue;
			add_ref(su, tu);
			if (sect != TEXT)
				su = -1; /* (a data item: no call) */
			if (su >= 0 && (r->or_type & RELSZ) == RELO2 && addr >= 1)
				call = at[-1] == 0x12 ? 2 : at[-1] == 0x02; /* lcall, ljmp */
			else if (su >= 0 && (r->or_type & RELSZ) == RELO8051A)
				call = (at[0] & 0x1f) == 0x11 ? 2 : 1;     /* acall, ajmp */
			if (call == 2 || (call == 1 && su != tu))
			{
				add_edge(su, tu);
				if (su == tu)
					units[su].self = 1;
			}
			else if (!call && entry(tm, toff))
				units[tu].taken = 1;
		}
	}
	for (u = 0; u < ind; u++)
	{
		if (units[u].asm_ && !returns(u))
			add_edge(u, ind);
		if (units[u].taken)
			add_edge(ind, u);
	}
}

/* Tarjan's components; nscc of them, numbered in reverse topological
 * order (a component's successors have smaller numbers). */
static int nscc, counter, *stk, nstk;

static void tarjan(int v)
{
	/* iterative, with an explicit stack of (node, next edge) */
	int* cs = xalloc(2 * (nunits + 1) * sizeof *cs);
	int ncs = 0;
	cs[ncs++] = v;
	cs[ncs++] = 0;
	units[v].idx = units[v].low = ++counter;
	stk[nstk++] = v;
	units[v].onstack = 1;
	while (ncs)
	{
		int x = cs[ncs - 2], e = cs[ncs - 1];
		if (e < units[x].nout)
		{
			int w = units[x].out[e];
			cs[ncs - 1]++;
			if (!units[w].idx)
			{
				units[w].idx = units[w].low = ++counter;
				stk[nstk++] = w;
				units[w].onstack = 1;
				cs[ncs++] = w;
				cs[ncs++] = 0;
			}
			else if (units[w].onstack && units[w].idx < units[x].low)
				units[x].low = units[w].idx;
			continue;
		}
		if (units[x].low == units[x].idx)
		{
			int w;
			do
			{
				w = stk[--nstk];
				units[w].onstack = 0;
				units[w].scc = nscc;
			} while (w != x);
			nscc++;
		}
		ncs -= 2;
		if (ncs && units[x].low < units[cs[ncs - 2]].low)
			units[cs[ncs - 2]].low = units[x].low;
	}
	free(cs);
}

static void reach(int from, int bit)
{
	int* q = xalloc((nunits + 1) * sizeof *q);
	int nq = 0, i;
	if (units[from].reach & bit)
	{
		free(q);
		return;
	}
	units[from].reach |= bit;
	q[nq++] = from;
	while (nq)
	{
		int x = q[--nq];
		for (i = 0; i < units[x].nout; i++)
		{
			int w = units[x].out[i];
			if (!(units[w].reach & bit))
			{
				units[w].reach |= bit;
				q[nq++] = w;
			}
		}
	}
	free(q);
}

/*
 * Blocks of the context bit: over the components in topological order,
 * a component's blocks start where those of its predecessors end. A
 * procedure that does not fit gets its frame variant.
 */
static void place(int bit, long xb, long ib, long* xend, long* iend)
{
	long* xin = xalloc(nscc * sizeof *xin);
	long* iin = xalloc(nscc * sizeof *iin);
	int c, u, i;
	*xend = xb;
	*iend = ib;
	for (c = 0; c < nscc; c++)
		xin[c] = xb, iin[c] = ib;
	/* the highest number has no predecessors */
	for (c = nscc - 1; c >= 0; c--)
	{
		long xo = xin[c], io = iin[c];
		for (u = 0; u < nunits; u++)
		{
			struct unit* x = &units[u];
			if (x->scc != c || !(x->reach & bit))
				continue;
			if (x->keep)
			{
				if (xin[c] + x->xs > xlimit || iin[c] + x->is > ilimit)
					x->keep = 0; /* (no room: the frame) */
				else
				{
					x->xoff = xin[c];
					x->ioff = iin[c];
					xo = xin[c] + x->xs;
					io = iin[c] + x->is;
				}
			}
		}
		if (xo > *xend)
			*xend = xo;
		if (io > *iend)
			*iend = io;
		for (u = 0; u < nunits; u++)
		{
			struct unit* x = &units[u];
			if (x->scc != c || !(x->reach & bit))
				continue;
			for (i = 0; i < x->nout; i++)
			{
				int d = units[x->out[i]].scc;
				if (d == c)
					continue;
				if (xo > xin[d])
					xin[d] = xo;
				if (io > iin[d])
					iin[d] = io;
			}
		}
	}
	free(xin);
	free(iin);
}

/* Whether module m defines one of the frame routines. */
static int frame_routines(int m)
{
	static const char* const rt[] = { ".pro", ".prop", ".unwind", ".unwp", ".poolld", ".lbadd", 0 };
	int i, k;
	for (k = 0; rt[k]; k++)
		for (i = 0; i < mods[m].h.oh_nname; i++)
			if ((mods[m].n[i].on_type & S_EXT) && (mods[m].n[i].on_type & S_TYP) != S_UND
			    && !strcmp(nm(&mods[m], i), rt[k]))
				return 1;
	return 0;
}

/*
 * Size. A static variant may be larger than the frame variant: its
 * addresses are its own, so fewer of its runs are shared in thunks. But
 * only frames link .pro, .unwind and the pool routines. So the choice
 * among the procedures that may keep their static variant counts what
 * the image would hold: per module the variants kept and the thunks
 * still called (a thunk only the deleted variants called goes), and the
 * frame routines if any frame stays. Starting from all static, then from
 * all frames, each procedure's other variant is tried in turn and kept
 * if the image gets smaller; the smaller result wins.
 */
struct tref {
	int u;   /* the procedure whose variant calls the thunk, -1: other code */
	int f;   /* ... its frame variant */
};
struct thunk {
	long size;
	struct tref* r;
	int nr;
};
static struct thunk* thunks;
static int nthunks;

static void find_thunks(void)
{
	int m, i, u;
	for (u = 0; u < ind; u++)
	{
		struct omod* o;
		if (units[u].asm_)
			continue;
		o = &mods[units[u].m];
		for (i = 0; i < o->h.oh_nname; i++)
		{
			const char* s = nm(o, i);
			if ((o->n[i].on_type & S_TYP) == S_MIN + TEXT && o->n[i].on_valu == units[u].start
			    && s[0] == '.' && s[1] == 'T' && s[2] >= '0' && s[2] <= '9')
				break;
		}
		if (i == o->h.oh_nname)
			continue;
		units[u].thunk = ++nthunks;
	}
	thunks = xalloc((nthunks + 1) * sizeof *thunks);
	for (u = 0; u < ind; u++)
		if (units[u].thunk)
			thunks[units[u].thunk - 1].size = units[u].end - units[u].start;
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		if (!o->be)
			continue;
		for (i = 0; i < o->h.oh_nrelo; i++)
		{
			struct outrelo* r = &o->r[i];
			struct outname* n;
			struct thunk* t;
			long toff;
			int su, tu;
			if (r->or_nami >= o->h.oh_nname || r->or_sect != S_MIN + TEXT
			    || (r->or_type & RELSZ) != RELO2 || r->or_addr + 2 > (long)o->s[TEXT].os_flen)
				continue;
			n = &o->n[r->or_nami];
			if ((n->on_type & S_TYP) != S_MIN + TEXT)
				continue;
			toff = n->on_type & S_SCT
			    ? read2((unsigned char*)o->emit[TEXT] + r->or_addr, r->or_type) : (long)n->on_valu;
			if ((tu = unit_at(m, toff)) < 0 || !units[tu].thunk
			    || (su = unit_at(m, r->or_addr)) < 0 || !units[su].live)
				continue;
			t = &thunks[units[tu].thunk - 1];
			t->r = realloc(t->r, (t->nr + 1) * sizeof *t->r);
			if (!t->r)
				fatal("overlay: out of memory");
			if (units[su].os >= 0 && r->or_addr >= units[su].os && r->or_addr < units[su].oe)
			{
				t->r[t->nr].u = su;
				t->r[t->nr].f = r->or_addr >= units[su].of;
			}
			else
				t->r[t->nr].u = -1;
			t->nr++;
		}
	}
}

/*
 * Runtime modules (not be's, not the frame routines) that only variants
 * call, such as the frame variants' load helpers or the static ones'
 * argument copy, are linked only if a variant that calls them stays:
 * they count like thunks (M3.19). One that anything else names -- code
 * outside the variants, another such module, data -- is linked anyway.
 */
static void find_rtmods(void)
{
	int m, i, md;
	int* t = xalloc((nmods + 1) * sizeof *t); /* thunk index + 1 */
	char* any = xalloc(nmods + 1);            /* linked anyway */

	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		for (i = 0; i < o->h.oh_nrelo; i++)
		{
			struct outrelo* r = &o->r[i];
			struct outname* n;
			struct gsym* g;
			struct thunk* th;
			int su;
			if (r->or_nami >= o->h.oh_nname)
				continue;
			n = &o->n[r->or_nami];
			if (!(n->on_type & S_EXT) || (n->on_type & S_TYP) != S_UND
			    || !(g = glook(nm(o, r->or_nami), 0)) || !g->defined || (md = g->m) == m)
				continue;
			if (mods[md].be || mods[md].h.oh_nsect <= TEXT || frame_routines(md) || any[md])
				continue;
			su = o->be && r->or_sect == S_MIN + TEXT ? unit_at(m, r->or_addr) : -1;
			if (su >= 0 && !units[su].live)
				continue; /* (gc deletes it) */
			if (su < 0 || units[su].os < 0 || r->or_addr < units[su].os
			    || r->or_addr >= units[su].oe)
			{
				any[md] = 1; /* named outside the variants */
				continue;
			}
			if (!t[md])
			{
				thunks = realloc(thunks, (nthunks + 1) * sizeof *thunks);
				if (!thunks)
					fatal("overlay: out of memory");
				memset(&thunks[nthunks], 0, sizeof *thunks);
				thunks[nthunks].size = mods[md].s[TEXT].os_size;
				t[md] = ++nthunks;
			}
			th = &thunks[t[md] - 1];
			th->r = realloc(th->r, (th->nr + 1) * sizeof *th->r);
			if (!th->r)
				fatal("overlay: out of memory");
			th->r[th->nr].u = su;
			th->r[th->nr].f = r->or_addr >= units[su].of;
			th->nr++;
		}
	}
	/* one linked anyway counts always (as the thunk loop counts u < 0) */
	for (md = 0; md < nmods; md++)
		if (any[md] && t[md])
			thunks[t[md] - 1].r[0].u = -1;
	free(t);
	free(any);
}

/* Bytes pass 1 drops from a variant as an entry nothing reaches (M3.24):
 * the static variant's argument loads before .R6_<p> when nothing names
 * _<p>, the frame variant's .OR_<p> tail when nothing names .R2_, .R4_ or .R6_<p>. */
static long entry_cut(struct unit* x, int frame)
{
	char buf[300];
	struct gsym* g;
	if (!refs_known_early || !x->name || strlen(x->name) > 250)
		return 0;
	if (!frame)
	{
		if (x->rs <= x->os || x->rs >= x->of)
			return 0;
		snprintf(buf, sizeof buf, "_%s", x->name);
		g = glook(buf, 0);
		return g && !g->ref ? x->rs - x->os : 0;
	}
	if (x->ror < x->of || x->ror >= x->oe)
		return 0;
	snprintf(buf, sizeof buf, ".R2_%s", x->name);
	if ((g = glook(buf, 0)) && g->ref)
		return 0;
	snprintf(buf, sizeof buf, ".R4_%s", x->name);
	if ((g = glook(buf, 0)) && g->ref)
		return 0;
	snprintf(buf, sizeof buf, ".R6_%s", x->name);
	if ((g = glook(buf, 0)) && g->ref)
		return 0;
	return x->oe - x->ror;
}

/* The bytes of the procedures with two variants, the thunks and (rt,
 * if a frame stays) the frame routines, as they would be linked. */
static long image(int need, long rt)
{
	long n = 0;
	int u, k, i;
	for (u = 0; u < ind; u++)
	{
		struct unit* x = &units[u];
		if (x->os < 0 || !x->live)
			continue;
		if (x->keep)
			n += x->of - x->os - entry_cut(x, 0);
		else
		{
			n += x->oe - x->of - entry_cut(x, 1);
			need = 1;
		}
	}
	for (k = 0; k < nthunks; k++)
		for (i = 0; i < thunks[k].nr; i++)
		{
			struct tref* r = &thunks[k].r[i];
			if (r->u < 0 || units[r->u].keep == !r->f)
			{
				n += thunks[k].size;
				break;
			}
		}
	return n + (need ? rt : 0);
}

/* Starting with every safe procedure's variant start (1 static, 0
 * frame), try the other one for each in turn; returns the image size. */
static long improve(char* safe, int start, int need, long rt)
{
	int u, better = 1;
	long best;
	for (u = 0; u < ind; u++)
		if (safe[u])
			units[u].keep = start;
	best = image(need, rt);
	while (better)
	{
		better = 0;
		for (u = 0; u < ind; u++)
		{
			long n;
			if (!safe[u])
				continue;
			units[u].keep = !units[u].keep;
			if ((n = image(need, rt)) < best)
			{
				best = n;
				better = 1;
			}
			else
				units[u].keep = !units[u].keep;
		}
	}
	return best;
}

static void choose(void)
{
	int m, i, u, need = 0;
	long rt = 0, a, b;
	char* safe = xalloc(ind + 1);
	char* keep = xalloc(ind + 1);

	/* a frame stays anyway: a procedure that must keep it, or code that
	 * builds one other than in a frame variant */
	for (u = 0; u < ind; u++)
	{
		safe[u] = units[u].os >= 0 && units[u].keep;
		if (units[u].os >= 0 && !units[u].keep && units[u].live)
			need = 1;
	}
	for (m = 0; m < nmods && !need; m++)
	{
		struct omod* o = &mods[m];
		if (frame_routines(m))
			continue;
		for (i = 0; i < o->h.oh_nrelo; i++)
		{
			struct outrelo* r = &o->r[i];
			const char* s = nm(o, r->or_nami);
			int su;
			if (strcmp(s, ".pro") && strcmp(s, ".prop"))
				continue;
			su = r->or_sect == S_MIN + TEXT ? unit_at(m, r->or_addr) : -1;
			if (su >= 0 && !units[su].live)
				continue; /* (gc deletes it) */
			if (su < 0 || units[su].os < 0 || r->or_addr < units[su].of)
				need = 1;
		}
	}
	for (m = 0; m < nmods; m++)
		if (frame_routines(m) && mods[m].h.oh_nsect > TEXT)
			rt += mods[m].s[TEXT].os_size;
	find_thunks();
	find_rtmods();
	a = improve(safe, 1, need, rt);
	for (u = 0; u < ind; u++)
		keep[u] = (char)units[u].keep;
	b = improve(safe, 0, need, rt);
	if (Verbose)
		fprintf(stderr, "static frames: %ld bytes from all static, %ld from all EM frames%s\n",
		    a, b, need ? " (some EM frame stays)" : "");
	if (a <= b)
		for (u = 0; u < ind; u++)
			units[u].keep = keep[u];
	free(safe);
	free(keep);
}

/*
 * Coroutine switches copy the EM stack: Occam's PAR forks by copying the
 * stack top (top_save, pc_fork), Modula-2's TRANSFER saves one chain of
 * procedures and resumes another (topsave, topload). Every procedure
 * that can be live across one -- that reaches one -- may have two
 * activations at once, and keeps its frame.
 */
static void switches(void)
{
	static const char* const sw[] = { "_topsave", "_topload", "_top_save", "_top_load",
		"_i51_hwsave", "_i51_hwload", 0 };
	int k, u, i, changed = 1;
	struct gsym* g;
	for (k = 0; sw[k]; k++)
		if ((g = glook(sw[k], 0)) && g->defined && g->sect == TEXT
		    && (u = unit_at(g->m, g->valu)) >= 0)
			units[u].sw = 1;
	while (changed)
	{
		changed = 0;
		for (u = 0; u < nunits; u++)
			for (i = 0; !units[u].sw && i < units[u].nout; i++)
				if (units[units[u].out[i]].sw)
					units[u].sw = changed = 1;
	}
}

/*
 * Section gc (I51-PLAN M3.26): a unit stays if a root reaches it through
 * references of any kind -- calls, jumps, an address taken in code
 * (a call through a pointer needs the address first), section-relative
 * addends (case tables). Roots: .start and main, the interrupt handlers
 * the vectors name, the names -u gives, every unit not be's (assembly
 * and the runtime: one unit, linked whole), the units data or code
 * outside the units refers to (a function pointer in an initialised
 * table), and every unit of a module whose text has a reference led
 * cannot follow. Pass 1 deletes the rest of each be module's text like a
 * variant not kept: the bytes, the relocations there (so the members of
 * archives that only those named are not linked) and the names there.
 */
static void gc(void)
{
	int* q = xalloc((nunits + nitems + 1) * sizeof *q);
	int nq = 0, u, i;
	size_t k;

	for (k = 0; k < gcap; k++)
		if (gtab[k].name && gtab[k].uroot && gtab[k].defined)
		{
			if (gtab[k].sect == TEXT && (u = unit_at(gtab[k].m, gtab[k].valu)) >= 0)
				units[u].root = 1;
			else if (DSECT(gtab[k].sect) && (u = item_at(gtab[k].m, gtab[k].sect, gtab[k].valu)) >= 0)
				units[u].root = 1;
		}
	for (u = 0; u < nunits + nitems; u++)
		if (u != ind && (nogc || units[u].mainroot || units[u].isrroot || units[u].asm_
		    || units[u].root || mods[units[u].m].opaque
		    || (units[u].dsect && mods[units[u].m].dopaque)))
		{
			units[u].live = 1;
			q[nq++] = u;
		}
	while (nq)
	{
		int x = q[--nq], w;
		for (i = 0; i < units[x].nref; i++)
		{
			w = units[x].ref[i];
			if (!units[w].live)
			{
				units[w].live = 1;
				q[nq++] = w;
			}
		}
		/* a data item's group stays with it */
		for (w = units[x].dsect ? units[x].gnext : x; w != x; w = units[w].gnext)
			if (!units[w].live)
			{
				units[w].live = 1;
				q[nq++] = w;
			}
	}
	for (k = 0; k < (size_t)nmods; k++)
		for (i = 0; i < mods[k].h.oh_nname; i++)
		{
			struct outname* n = &mods[k].n[i];
			struct gsym* g;
			int t = (n->on_type & S_TYP) - S_MIN;
			if ((n->on_type & S_EXT) && (t == TEXT || DSECT(t))
			    && !(n->on_type & S_SCT) && n->on_mptr
			    && (u = t == TEXT ? unit_at(k, n->on_valu) : item_at(k, t, n->on_valu)) >= 0
			    && !units[u].live
			    && (g = glook(n->on_mptr, 0)) && g->m == (int)k)
				g->gone = 1;
		}
	for (u = 0; u < nunits + nitems; u++)
		if (u != ind && !units[u].live)
		{
			mods[units[u].m].dead = 1;
			if (Verbose && units[u].dsect)
			{
				/* (its first name) */
				struct omod* o = &mods[units[u].m];
				const char* t = "(data)";
				for (i = 0; i < o->h.oh_nname; i++)
					if ((o->n[i].on_type & S_TYP) == S_MIN + units[u].dsect
					    && !(o->n[i].on_type & S_SCT) && (long)o->n[i].on_valu == units[u].start
					    && nm(o, i)[0] && strncmp(nm(o, i), ".O", 2))
					{
						t = nm(o, i);
						break;
					}
				fprintf(stderr, "%s: %s: data removed, unreferenced (%ld bytes)\n",
				    o->file, t, units[u].end - units[u].start);
			}
			else if (Verbose)
				fprintf(stderr, "%s: %s: removed, unreferenced (%ld bytes)\n",
				    mods[units[u].m].file, units[u].name ? units[u].name : "(unit)",
				    units[u].end - units[u].start);
		}
	units[ind].live = 1;
	/* the names that kept code or data refers to by relocation */
	for (k = 0; k < (size_t)nmods; k++)
	{
		struct omod* o = &mods[k];
		for (i = 0; i < o->h.oh_nrelo; i++)
		{
			struct outrelo* r = &o->r[i];
			int sect = r->or_sect - S_MIN, x;
			struct gsym* g;
			if (r->or_nami >= o->h.oh_nname || !o->n[r->or_nami].on_mptr
			    || (o->n[r->or_nami].on_type & S_TYP) != S_UND)
				continue;
			x = sect == TEXT ? unit_at(k, r->or_addr) : DSECT(sect) ? item_at(k, sect, r->or_addr) : -1;
			if ((x < 0 || units[x].live) && (g = glook(o->n[r->or_nami].on_mptr, 0)))
				g->kref = 1;
		}
	}
	free(q);
}

static void analyse(void)
{
	int u;
	long xend, iend, xend2, iend2;
	int* size;

	build_units();
	build_items();
	build_edges();
	refs_known_early = 1;
	gc();
	switches();
	stk = xalloc((nunits + 1) * sizeof *stk);
	for (u = 0; u < nunits; u++)
		if (!units[u].idx)
			tarjan(u);
	size = xalloc(nscc * sizeof *size);
	for (u = 0; u < nunits; u++)
		size[units[u].scc]++;
	for (u = 0; u < nunits; u++)
	{
		if (units[u].mainroot)
			reach(u, 1);
		if (units[u].isrroot)
			reach(u, 2);
	}
	for (u = 0; u < nunits; u++)
	{
		struct unit* x = &units[u];
		/* (what no root reaches never runs: placed as the program's,
		 * unless gc deletes it) */
		if (!x->live)
			x->reach = 0;
		else if (!x->reach)
			x->reach = 1;
		x->keep = x->os >= 0 && x->live && size[x->scc] == 1 && !x->self && !x->sw
		    && (x->reach == 1 || x->reach == 2);
	}
	choose();
	/* the program's blocks, then the interrupts' above them */
	place(1, 0, 0, &xend, &iend);
	place(2, xend, iend, &xend2, &iend2);
	ovl_xsize = xend2;
	ovl_isize = iend2;
	if (Verbose)
		for (u = 0; u < nunits; u++)
			if (units[u].os >= 0 && units[u].live)
				fprintf(stderr, "%s: %s: %s frame (%s%s%s)\n", mods[units[u].m].file,
				    units[u].name, units[u].keep ? "static" : "EM",
				    units[u].reach == 3 ? "program and interrupts"
				    : units[u].reach == 2 ? "interrupts" : "program",
				    size[units[u].scc] > 1 || units[u].self ? ", recursive"
				    : units[u].sw ? ", coroutine switch" : "",
				    units[u].taken ? ", address taken" : "");
	free(size);
}

/*
 * -O<idata base>:<idata limit>:<xdata limit>: read the program as pass 1
 * will and decide every procedure's variant and blocks.
 */
void ovl_pass0(char** argv)
{
	char** a;
	long b2 = 0, data = 0, bss = 0, idata = 0;
	int m;
	size_t i;

	for (a = argv + 1; *a; a++)
		if (!strcmp(*a, "-r") || !strcmp(*a, "-c"))
			return; /* relocatable output: frames */
	for (a = argv + 1; *a; a++)
	{
		const char* s = *a;
		if (s[0] != '-')
		{
			FILE* f = fopen(s, "rb");
			unsigned short magic;
			if (!f)
				fatal("can't read %s", s);
			magic = rd_unsigned2(f);
			if (magic == O_MAGIC)
			{
				if (fseek(f, 0L, SEEK_SET) != 0)
					fatal("%s: cannot seek to offset 0", s);
				read_mod(f, s, -1);
			}
			else if (magic == ARMAG || magic == AALMAG)
				read_arch(f, s);
			else
				fatal("%s: wrong magic number", s);
			fclose(f);
			continue;
		}
		switch (s[1])
		{
			case 'o':
				if (a[1])
					a++;
				break;
			case 'u':
				if (a[1])
				{
					struct gsym* g = glook(*++a, 1);
					g->uroot = g->named = 1;
				}
				break;
			case 'k':
				nogc = 1;
				break;
			case 'b':
				if (s[2] == '2' && s[3] == ':')
					b2 = strtol(s + 4, NULL, 0);
				break;
			case 'v':
				Verbose = 1; /* (pass 1 reads the flags later) */
				break;
			case 'O':
				s += 2;
				ovl_ibase = getnum(&s);
				if (*s == ':')
					s++;
				ilimit = getnum(&s);
				if (*s == ':')
					s++;
				xlimit = getnum(&s);
				break;
		}
	}
	/* room: below the limits, after what every module (a superset) has */
	for (m = 0; m < nmods; m++)
	{
		struct omod* o = &mods[m];
		if (o->h.oh_nsect > BSS)
			data += o->s[BSS - 1].os_size, bss += o->s[BSS].os_size;
		if (o->h.oh_nsect > IBSS)
			idata += o->s[IDATA].os_size + o->s[IBSS].os_size;
	}
	for (i = 0; i < gcap; i++)
		if (gtab[i].name && gtab[i].comm)
		{
			if (gtab[i].sect == IDATA || gtab[i].sect == IBSS)
				idata += gtab[i].comm;
			else
				bss += gtab[i].comm;
		}
	xbase = b2 + data + bss;
	xlimit = xlimit > xbase ? xlimit - xbase : 0;
	ilimit = ilimit > ovl_ibase + idata ? ilimit - ovl_ibase - idata : 0;
	analyse();
	refs_known = 1;
}

/* ------------------------------------------------------------ pass 1 */

/* The module pass 1 reads: pass 0 must have read it too, or the call
 * graph would lack its calls. */
static int module(const char* file)
{
	int m;
	for (m = 0; m < nmods; m++)
		if (mods[m].pos == ovl_pos && !strcmp(mods[m].file, file))
			return m;
	fatal("overlay: %s was not analysed", file);
	return -1;
}

/* The decision for the procedure name of the module being read. */
static struct unit* decision(const char* file, const char* name)
{
	int m, u;
	if (ovl_ibase < 0)
		return NULL;
	m = module(file);
	for (u = mods[m].u0; u < mods[m].u0 + mods[m].nu; u++)
		if (units[u].name && !strcmp(units[u].name, name))
			return &units[u];
	fatal("overlay: %s: %s was not analysed", file, name);
	return NULL;
}

struct cut {
	long from, to;
	int keepstart; /* names at from stay (the procedure's label) */
	int gc;        /* a unit nothing reaches: its names go, global or not */
	long kfrom, kto; /* the variant kept */
};

static int cmp_cut(const void* a, const void* b)
{
	long x = ((const struct cut*)a)->from, y = ((const struct cut*)b)->from;
	return x < y ? -1 : x > y;
}

static long moved(struct cut* c, int nc, long v)
{
	long d = 0;
	int i;
	for (i = 0; i < nc; i++)
		if (v >= c[i].to)
			d += c[i].to - c[i].from;
		else if (v > c[i].from)
			d += v - c[i].from;
	return v - d;
}

static int inside(struct cut* c, int nc, long v, int name)
{
	int i;
	for (i = 0; i < nc; i++)
		if (v > c[i].from && v < c[i].to)
			return 1;
		else if (name && v == c[i].from && v < c[i].to && !c[i].keepstart)
			return 1;
		else if (!name && v == c[i].from && v < c[i].to)
			return 1;
	return 0;
}

/* <p> if s is a register entry .R2_<p>, .R4_<p> or .R6_<p> (mach/i51/be,
 * I51-PLAN M3.24), else NULL. */
static const char* rentry(const char* s)
{
	if (s[0] == '.' && s[1] == 'R' && (s[2] == '2' || s[2] == '4' || s[2] == '6') && s[3] == '_')
		return s + 4;
	return NULL;
}

/* The frame variant's register entry .OR_<p> (mach/i51/be, I51-PLAN
 * M3.24): where .R2_/.R4_/.R6_<p>, in the static variant, go when that is deleted.
 * -1 if there is none. */
static long reg_entry(struct outname* n, int nn, char* chars, long charoff, long nchar,
    const char* p)
{
	int k;
	for (k = 0; k < nn; k++)
	{
		const char* t = n[k].on_foff >= charoff && n[k].on_foff < charoff + nchar
		    ? chars + (n[k].on_foff - charoff) : "";
		if ((n[k].on_type & S_TYP) == S_MIN + TEXT && !(n[k].on_type & S_SCT)
		    && !strncmp(t, ".OR_", 4) && !strcmp(t + 4, p))
			return n[k].on_valu;
	}
	return -1;
}

/* The address in the kept variant of c of the instruction label at v in
 * the deleted one: be numbers a procedure's labels .I<variant>_<label>
 * alike in both. -1 if there is none. */
static long counterpart(struct outname* n, int nn, char* chars, long charoff, long nchar,
    struct cut* c, long v)
{
	int i, k;
	for (i = 0; i < nn; i++)
	{
		const char* s = n[i].on_foff >= charoff && n[i].on_foff < charoff + nchar
		    ? chars + (n[i].on_foff - charoff) : "";
		const char* l;
		if ((n[i].on_type & S_TYP) == S_MIN + TEXT && !(n[i].on_type & S_SCT)
		    && n[i].on_valu == v && rentry(s))
		{
			long w = reg_entry(n, nn, chars, charoff, nchar, rentry(s));
			if (w >= c->kfrom && w < c->kto)
				return w;
		}
		if ((n[i].on_type & S_TYP) != S_MIN + TEXT || (n[i].on_type & S_SCT)
		    || n[i].on_valu != v || strncmp(s, ".I", 2) || !(l = strchr(s, '_')))
			continue;
		for (k = 0; k < nn; k++)
		{
			const char* t = n[k].on_foff >= charoff && n[k].on_foff < charoff + nchar
			    ? chars + (n[k].on_foff - charoff) : "";
			const char* m;
			if ((n[k].on_type & S_TYP) == S_MIN + TEXT && !(n[k].on_type & S_SCT)
			    && n[k].on_valu >= c->kfrom && n[k].on_valu < c->kto
			    && !strncmp(t, ".I", 2) && (m = strchr(t, '_')) && !strcmp(m, l))
				return n[k].on_valu;
		}
	}
	return -1;
}

/*
 * be's thunks (.T<n>, each a unit at the end of the text) that only the
 * deleted variants called go too.
 */
static void dead_thunks(struct outhead* h, struct outname* n, char* chars,
    long charoff, struct outrelo* r, struct cut* cut, int* ncut)
{
	struct outsect* s = (struct outsect*)modulptr(IND_SECT(*h));
	long* us = xalloc((h->oh_nname + 1) * sizeof *us);
	char* live;
	int nu = 0, i, k, nv = *ncut;

#define NM(k) (n[k].on_foff >= charoff && n[k].on_foff < charoff + (long)h->oh_nchar \
    ? chars + (n[k].on_foff - charoff) : "")
	for (i = 0; i < h->oh_nname; i++)
		if ((n[i].on_type & S_TYP) == S_MIN + TEXT && !strncmp(NM(i), ".OU", 3))
			us[nu++] = n[i].on_valu;
	qsort(us, nu, sizeof *us, cmp_long);
	us[nu] = s[TEXT].os_size;
	live = xalloc(nu + 1);
	for (i = 0; i < h->oh_nrelo; i++)
	{
		struct outrelo* x = &r[i];
		struct outname* t;
		long v;
		if (x->or_nami >= h->oh_nname || (x->or_sect - S_MIN == TEXT
		    && inside(cut, nv, x->or_addr, 0)))
			continue;
		t = &n[x->or_nami];
		if ((t->on_type & S_TYP) != S_MIN + TEXT)
			continue;
		if (t->on_type & S_SCT)
		{
			int sect = x->or_sect - S_MIN;
			unsigned char* at;
			if ((x->or_type & RELSZ) != RELO2)
				continue;
			at = (unsigned char*)address(ALLOEMIT + sect,
			    *((ind_t*)modulptr(IND_EMIT(*h)) + sect)) + x->or_addr;
			v = read2(at, x->or_type);
		}
		else
			v = t->on_valu;
		for (k = 0; k < nu; k++)
			if (v >= us[k] && v < us[k + 1])
				live[k] = 1;
	}
	for (k = 0; k < nu; k++)
	{
		if (live[k] || inside(cut, nv, us[k], 0))
			continue; /* (called, or gc deletes it already) */
		for (i = 0; i < h->oh_nname; i++)
			if ((n[i].on_type & S_TYP) == S_MIN + TEXT && n[i].on_valu == us[k]
			    && !strncmp(NM(i), ".T", 2) && NM(i)[2] >= '0' && NM(i)[2] <= '9')
				break;
		if (i == h->oh_nname)
			continue; /* not a thunk */
		cut[*ncut].from = us[k];
		cut[*ncut].to = us[k + 1];
		cut[*ncut].kfrom = cut[*ncut].kto = -1;
		cut[*ncut].keepstart = 0;
		(*ncut)++;
	}
#undef NM
	free(us);
	free(live);
}

static void write2(unsigned char* p, long v, int type)
{
	if (type & RELBR)
	{
		p[0] = (v >> 8) & 0xff;
		p[1] = v & 0xff;
	}
	else
	{
		p[1] = (v >> 8) & 0xff;
		p[0] = v & 0xff;
	}
}

/*
 * A name the code or data gc deletes refers to stays undefined if kept
 * code or data names it too and more than one archive member defines it:
 * pass 1 then links the member pass 0 chose, not a later archive's
 * (cemcom -F's `.data2 __doprnt_flt` picks libfp's formatter over libc's
 * stub). The name is wanted anyway, so this costs nothing.
 */
static int keep_undef(struct outname* x, const char* name)
{
	struct gsym* g;
	return (x->on_type & S_TYP) == S_UND && (g = glook(name, 0)) && g->kref && g->offers > 1;
}

/*
 * The module pass 1 has just read (in core, with its names not yet
 * entered): keep one variant of each procedure that has two.
 */
void ovl_rewrite(char* file)
{
	struct outhead* h = (struct outhead*)modulptr(IND_HEAD);
	struct outsect* s = (struct outsect*)modulptr(IND_SECT(*h));
	struct outname* n = (struct outname*)modulptr(IND_NAME(*h));
	char* chars = (char*)modulptr(IND_CHAR(*h));
	long charoff = OFF_CHAR(*h);
	struct outrelo* r;
	struct cut* cut;
	int ncut = 0, i, j, m, ngc, k;
	struct cut* dcut[IBSS + 1] = { NULL };
	int ndcut[IBSS + 1] = { 0 };
	char* used;
	char* gcname;
	long d, v;
	unsigned char* text;
	extern struct orig relorig[];
	extern struct outhead outhead;
	extern int flagword;

#define NAME(k) (n[k].on_foff >= charoff && n[k].on_foff < charoff + (long)h->oh_nchar \
    ? chars + (n[k].on_foff - charoff) : "")

	m = ovl_ibase >= 0 ? module(file) : -1;
	for (i = 0; i < h->oh_nname; i++)
		if (!strncmp(NAME(i), ".OS_", 4) || (refs_known && rentry(NAME(i))))
			break;
	if (i == h->oh_nname && !(m >= 0 && mods[m].dead))
	{
		/* a name of code gc deletes, which this module names without a
		 * relocation (.define): forgotten, not undefined */
		for (i = 0; refs_known && i < h->oh_nname; i++)
		{
			struct gsym* g;
			if ((n[i].on_type & S_EXT) && (n[i].on_type & S_TYP) == S_UND
			    && (g = glook(NAME(i), 0)) && g->gone)
			{
				for (j = 0; j < h->oh_nrelo; j++)
					if (((struct outrelo*)address(ALLORELO,
					    *(ind_t*)modulptr(IND_RELO(*h))))[j].or_nami == i)
						fatal("overlay: %s: %s deleted but named", file, NAME(i));
				n[i].on_foff = 0;
				n[i].on_type = S_ABS;
				n[i].on_valu = 0;
			}
		}
		return;
	}
	if (!incore)
		fatal("overlay: %s: the program does not fit in core", file);
	if (flagword & (RFLAG | CFLAG))
		ovl_ibase = -1; /* relocatable output: frames */
	cut = xalloc((3 * (h->oh_nname + 1) + (m >= 0 ? mods[m].nu : 0)) * sizeof *cut);
	r = (struct outrelo*)address(ALLORELO, *(ind_t*)modulptr(IND_RELO(*h)));
	text = (unsigned char*)address(ALLOEMIT + TEXT, *(ind_t*)modulptr(IND_EMIT(*h)));

	/* gc: the units nothing reaches (pass 0 read the same bytes) */
	for (j = 0; m >= 0 && j < mods[m].nu; j++)
	{
		struct unit* u = &units[mods[m].u0 + j];
		if (u->live || u->asm_)
			continue;
		if (ncut && cut[ncut - 1].to == u->start)
			cut[ncut - 1].to = u->end; /* (one cut) */
		else
		{
			cut[ncut].from = u->start;
			cut[ncut].to = u->end;
			cut[ncut].kfrom = cut[ncut].kto = -1;
			cut[ncut].keepstart = 0;
			cut[ncut++].gc = 1;
		}
	}
	ngc = ncut;

	/* data gc: the items nothing reaches */
	for (k = ROM; m >= 0 && mods[m].dgc && k <= IBSS; k++)
	{
		if (!DSECT(k))
			continue;
		dcut[k] = xalloc((mods[m].dn[k] + 1) * sizeof *dcut[k]);
		for (j = 0; j < mods[m].dn[k]; j++)
		{
			struct unit* u = &units[nunits + mods[m].d0[k] + j];
			if (u->live)
				continue;
			if (ndcut[k] && dcut[k][ndcut[k] - 1].to == u->start)
				dcut[k][ndcut[k] - 1].to = u->end;
			else
			{
				dcut[k][ndcut[k]].from = u->start;
				dcut[k][ndcut[k]].to = u->end;
				dcut[k][ndcut[k]].kfrom = dcut[k][ndcut[k]].kto = -1;
				dcut[k][ndcut[k]].keepstart = 0;
				dcut[k][ndcut[k]++].gc = 1;
			}
		}
	}

	/* the cuts */
	for (i = 0; i < h->oh_nname; i++)
	{
		const char* nmi = NAME(i);
		long os = n[i].on_valu, of = -1, oe = -1;
		struct unit* u;
		if (strncmp(nmi, ".OS_", 4))
			continue;
		for (j = 0; j < h->oh_nname; j++)
		{
			const char* t = NAME(j);
			if (t[0] == '.' && t[1] == 'O' && t[3] == '_' && !strcmp(t + 4, nmi + 4))
			{
				if (t[2] == 'F')
					of = n[j].on_valu;
				else if (t[2] == 'E')
					oe = n[j].on_valu;
			}
		}
		if (of < os || oe < of)
			fatal("overlay: %s: bad variants of %s", file, nmi + 4);
		if (inside(cut, ngc, os, 0))
			continue; /* gc deletes the procedure */
		u = decision(file, nmi + 4);
		if (u && u->keep)
		{
			cut[ncut].from = of;
			cut[ncut].to = oe;
			cut[ncut].kfrom = os;
			cut[ncut].kto = of;
			cut[ncut++].keepstart = 0;
		}
		else
		{
			cut[ncut].from = os;
			cut[ncut].to = of;
			cut[ncut].kfrom = of;
			cut[ncut].kto = oe;
			cut[ncut++].keepstart = 1;
		}
	}
	/* M3.24: an entry nothing reaches goes. A procedure's entries _<p>,
	 * .R2_<p>, .R4_<p> and .R6_<p> come before its body, which starts at the last
	 * of them; the code from an entry no relocation reaches up to the next
	 * entry (argument loads, lcall .rfrmN, the .R2_ adapter) goes, and so
	 * does the frame variant's .OR_<p> tail if neither register entry is
	 * reached. Within a static variant only while that is kept. */
	for (i = 0; refs_known && ovl_ibase >= 0 && i < h->oh_nname; i++)
	{
		const char* nmi = NAME(i);
		const char* p = rentry(nmi);
		long os = -1, of = -1, orr = -1, oe = -1, pos[4], body = -1;
		int ref[4], np = 0, keep = 1, refr = 0, a, b;
		if (!p || nmi[2] != '4' || (n[i].on_type & S_TYP) != S_MIN + TEXT
		    || (n[i].on_type & S_SCT) || inside(cut, ngc, n[i].on_valu, 0))
			continue;
		for (j = 0; j < h->oh_nname; j++)
		{
			const char* t = NAME(j);
			if ((n[j].on_type & S_TYP) == S_MIN + TEXT && !(n[j].on_type & S_SCT)
			    && t[0] == '.' && t[1] == 'O' && t[3] == '_' && !strcmp(t + 4, p))
			{
				if (t[2] == 'S')
					os = n[j].on_valu;
				else if (t[2] == 'F')
					of = n[j].on_valu;
				else if (t[2] == 'R')
					orr = n[j].on_valu;
				else if (t[2] == 'E')
					oe = n[j].on_valu;
			}
		}
		if (os >= 0)
		{
			struct unit* u = decision(file, p);
			keep = u && u->keep;
		}
		for (j = 0; j < h->oh_nname; j++)
		{
			const char* t = NAME(j);
			struct gsym* g;
			long v = n[j].on_valu;
			if ((n[j].on_type & S_TYP) != S_MIN + TEXT || (n[j].on_type & S_SCT)
			    || !((t[0] == '_' && !strcmp(t + 1, p)) || ((a = 0, rentry(t)) && !strcmp(rentry(t), p))))
				continue;
			g = glook(t, 0);
			if (t[0] != '_' && g && g->ref)
				refr = 1;
			if (os >= 0 && !keep && v > os && v < of)
				continue; /* in the static variant, which goes */
			for (a = 0; a < np && pos[a] != v; a++)
				;
			if (a == np)
			{
				if (np == 4)
					break;
				pos[np] = v;
				ref[np++] = 0;
			}
			ref[a] |= !g || g->ref;
			if (v > body)
				body = v;
		}
		for (a = 0; a < np; a++)
		{
			long next = body;
			if (pos[a] == body || ref[a])
				continue;
			for (b = 0; b < np; b++)
				if (pos[b] > pos[a] && pos[b] < next)
					next = pos[b];
			cut[ncut].from = pos[a];
			cut[ncut].to = next;
			cut[ncut].kfrom = cut[ncut].kto = -1;
			cut[ncut++].keepstart = 1;
		}
		if (os >= 0 && !keep && !refr && orr >= 0 && oe > orr)
		{
			cut[ncut].from = orr;
			cut[ncut].to = oe;
			cut[ncut].kfrom = cut[ncut].kto = -1;
			cut[ncut++].keepstart = 0;
		}
	}
	dead_thunks(h, n, chars, charoff, r, cut, &ncut);
	qsort(cut, ncut, sizeof *cut, cmp_cut);
	for (i = 1; i < ncut; i++)
		if (cut[i].from < cut[i - 1].to)
			fatal("overlay: %s: variants overlap", file);

	/* section-relative addends into the text move first, while the
	 * relocations still say where they are */
	for (i = 0; i < h->oh_nrelo; i++)
	{
		struct outrelo* x = &r[i];
		int sect = x->or_sect - S_MIN;
		unsigned char* at;
		if (x->or_nami >= h->oh_nname || !(n[x->or_nami].on_type & S_SCT)
		    || (n[x->or_nami].on_type & S_TYP) != S_MIN + TEXT)
			continue;
		if (sect == TEXT && inside(cut, ncut, x->or_addr, 0))
			continue;
		if (DSECT(sect) && inside(dcut[sect], ndcut[sect], x->or_addr, 0))
			continue; /* (data gc deletes it) */
		if ((x->or_type & RELSZ) != RELO2)
			fatal("overlay: %s: unexpected relocation into text", file);
		at = (unsigned char*)address(ALLOEMIT + sect, *((ind_t*)modulptr(IND_EMIT(*h)) + sect))
		    + x->or_addr;
		v = read2(at, x->or_type);
		if (inside(cut, ncut, v, 1))
		{
			/* into the variant deleted (a case table: data both
			 * variants share): the same label in the one kept */
			for (j = 0; j < ncut && !(v >= cut[j].from && v < cut[j].to); j++)
				;
			v = counterpart(n, h->oh_nname, chars, charoff, h->oh_nchar, &cut[j], v);
			if (v < 0)
				fatal("overlay: %s: a reference into a deleted variant", file);
		}
		write2(at, moved(cut, ncut, v), x->or_type);
	}

	/* data gc: section-relative addends into the data move down */
	for (i = 0; i < h->oh_nrelo; i++)
	{
		struct outrelo* x = &r[i];
		int sect = x->or_sect - S_MIN, ts;
		unsigned char* at;
		long b;
		if (x->or_nami >= h->oh_nname || !(n[x->or_nami].on_type & S_SCT))
			continue;
		ts = (n[x->or_nami].on_type & S_TYP) - S_MIN;
		if (!DSECT(ts) || !ndcut[ts])
			continue;
		if ((sect == TEXT && inside(cut, ncut, x->or_addr, 0))
		    || (DSECT(sect) && inside(dcut[sect], ndcut[sect], x->or_addr, 0)))
			continue;
		at = (unsigned char*)address(ALLOEMIT + sect, *((ind_t*)modulptr(IND_EMIT(*h)) + sect))
		    + x->or_addr;
		if ((x->or_type & RELSZ) == RELO1 && (ts == IDATA || ts == IBSS))
		{
			if (inside(dcut[ts], ndcut[ts], *at, 0))
				fatal("overlay: %s: a reference into deleted data", file);
			*at = moved(dcut[ts], ndcut[ts], *at);
			continue;
		}
		if ((x->or_type & RELSZ) != RELO2)
			fatal("overlay: %s: unexpected relocation into data", file);
		v = read2(at, x->or_type);
		b = ts == ROM && v >= 0x8000 ? 0x8000 : 0; /* the code window's bias */
		if (inside(dcut[ts], ndcut[ts], v - b, 0))
			fatal("overlay: %s: a reference into deleted data", file);
		write2(at, moved(dcut[ts], ndcut[ts], v - b) + b, x->or_type);
	}
	for (k = ROM; k <= IBSS; k++)
	{
		long w = 0, e, z = 0;
		char* p;
		if (!ndcut[k])
			continue;
		p = address(ALLOEMIT + k, *((ind_t*)modulptr(IND_EMIT(*h)) + k));
		for (e = 0; e < (long)s[k].os_flen; e++)
			if (!inside(dcut[k], ndcut[k], e, 0))
				p[w++] = p[e];
		d = s[k].os_flen - w;
		for (j = 0; j < ndcut[k]; j++)
			z += dcut[k][j].to - dcut[k][j].from;
		s[k].os_flen -= d;
		s[k].os_size -= z;
		mems[ALLOEMIT + k].mem_full -= d;
		mems[ALLOEMIT + k].mem_left += d;
		outhead.oh_nemit -= d;
	}

	/* the bytes */
	d = 0;
	{
		long w = 0, k;
		for (k = 0; k < (long)s[TEXT].os_flen; k++)
			if (!inside(cut, ncut, k, 0))
				text[w++] = text[k];
		d = s[TEXT].os_flen - w;
	}
	s[TEXT].os_flen -= d;
	s[TEXT].os_size -= d;
	mems[ALLOEMIT + TEXT].mem_full -= d;
	mems[ALLOEMIT + TEXT].mem_left += d;
	outhead.oh_nemit -= d; /* (process() adds the module's unchanged count) */

	/* the relocations: those in the deleted code go (in place: an
	 * absolute one-byte relocation at the text's start, which changes
	 * nothing), the others move; idata blocks are patched in */
	used = xalloc(h->oh_nname + 1);
	for (i = 0; i < h->oh_nrelo; i++)
	{
		struct outrelo* x = &r[i];
		const char* t = x->or_nami < h->oh_nname ? NAME(x->or_nami) : "";
		if (x->or_sect - S_MIN == TEXT)
		{
			if (inside(cut, ncut, x->or_addr, 0))
			{
				if (x->or_nami < h->oh_nname && inside(cut, ngc, x->or_addr, 0)
				    && keep_undef(&n[x->or_nami], NAME(x->or_nami)))
					used[x->or_nami] = 1; /* (a unit gc deletes) */
				goto drop;
			}
			x->or_addr = moved(cut, ncut, x->or_addr);
		}
		else if (DSECT(x->or_sect - S_MIN) && ndcut[x->or_sect - S_MIN])
		{
			k = x->or_sect - S_MIN;
			if (inside(dcut[k], ndcut[k], x->or_addr, 0))
			{
				if (x->or_nami < h->oh_nname && keep_undef(&n[x->or_nami], NAME(x->or_nami)))
					used[x->or_nami] = 1; /* (deleted data) */
				goto drop;
			}
			x->or_addr = moved(dcut[k], ndcut[k], x->or_addr);
		}
		if (!strncmp(t, ".Oi_", 4))
		{
			struct unit* u = decision(file, t + 4);
			unsigned char* at = (unsigned char*)address(ALLOEMIT + x->or_sect - S_MIN,
			    *((ind_t*)modulptr(IND_EMIT(*h)) + x->or_sect - S_MIN)) + x->or_addr;
			if (u && u->keep && (x->or_type & RELSZ) != RELO1)
				fatal("overlay: %s: bad reference to %s", file, t);
			if (u && u->keep)
				*at = (*at + ovl_ibase + u->ioff) & 0xff;
			goto drop; /* (else: in a thunk only the static variant called) */
		}
		if (!strncmp(t, ".Ox_", 4))
		{
			struct unit* u = decision(file, t + 4);
			if (!u || !u->keep)
				goto drop;
		}
		if (x->or_nami < h->oh_nname)
			used[x->or_nami] = 1;
		continue;
	drop:
		x->or_type = RELO1;
		x->or_sect = S_MIN + TEXT;
		x->or_addr = 0;
		x->or_nami = h->oh_nname;
	}

	/* the names */
	gcname = xalloc(h->oh_nname + 1);
	for (i = 0; ngc && i < h->oh_nname; i++)
	{
		const char* t = NAME(i);
		if (t[0] != '.' || t[1] != 'O' || !t[2] || t[3] != '_')
			continue;
		for (j = 0; j < h->oh_nname; j++)
			if (!strncmp(NAME(j), ".OS_", 4) && !strcmp(NAME(j) + 4, t + 4)
			    && (n[j].on_type & S_TYP) == S_MIN + TEXT && inside(cut, ngc, n[j].on_valu, 0))
				gcname[i] = 1;
	}
	for (i = 0; i < h->oh_nname; i++)
	{
		struct outname* x = &n[i];
		const char* t = NAME(i);
		int typ = x->on_type & S_TYP;
		if (!strncmp(t, ".Ox_", 4) || !strncmp(t, ".Oi_", 4))
		{
			struct unit* u = ovl_ibase >= 0 && used[i] | (t[2] == 'i') ? decision(file, t + 4) : NULL;
			if (u && u->keep && t[2] == 'x')
			{
				/* a label in bss: the block (relocations name it) */
				x->on_type = S_MIN + BSS;
				x->on_valu = u->xoff - relorig[BSS].org_size;
			}
			else if (u && u->keep)
			{
				x->on_type = S_ABS; /* for the symbol table */
				x->on_valu = ovl_ibase + u->ioff;
			}
			else
				goto forget;
			continue;
		}
		if ((x->on_type & S_EXT) && typ == S_UND && !used[i])
			goto forget; /* only the deleted code wanted it */
		if (gcname[i])
			goto forget; /* .OE_, .OX_, .OI_<p> of a procedure gc deletes */
		if (m >= 0 && mods[m].dgc && t[0] == '.' && t[1] == 'O' && t[2] == 'G')
			goto forget; /* be's data groups (pass 0 read them) */
		if (DSECT(typ - S_MIN) && !(x->on_type & S_SCT) && ndcut[typ - S_MIN])
		{
			k = typ - S_MIN;
			if (inside(dcut[k], ndcut[k], x->on_valu, 1))
				goto forget; /* data nothing refers to */
			x->on_valu = moved(dcut[k], ndcut[k], x->on_valu);
			continue;
		}
		if (typ != S_MIN + TEXT || (x->on_type & S_SCT))
			continue;
		if ((flagword & RFLAG) && t[0] == '.' && t[1] == 'O' && strchr("SFE", t[2]) && t[3] == '_')
			goto forget; /* (a relocatable output: the variants are decided) */
		if (inside(cut, ncut, x->on_valu, 1))
		{
			long w;
			for (j = 0; j < ncut; j++)
				if (cut[j].gc && x->on_valu >= cut[j].from && x->on_valu < cut[j].to)
					goto forget; /* (nothing refers to it) */
			w = rentry(t)
			    ? reg_entry(n, h->oh_nname, chars, charoff, h->oh_nchar, rentry(t)) : -1;
			if (w >= 0 && !inside(cut, ncut, w, 1))
			{
				/* a register entry: the kept variant's */
				x->on_valu = moved(cut, ncut, w);
				continue;
			}
			if (rentry(t))
			{
				/* a register entry nothing reaches: its tail went too
				 * (a relocation naming it would have kept that) */
				struct gsym* g = glook(t, 0);
				if (g && g->ref)
					fatal("overlay: %s: %s in a deleted variant", file, t);
				goto forget;
			}
			if (x->on_type & S_EXT)
				fatal("overlay: %s: %s in a deleted variant", file, t);
			goto forget;
		}
		x->on_valu = moved(cut, ncut, x->on_valu);
		continue;
	forget:
		x->on_foff = 0;
		x->on_type = S_ABS;
		x->on_valu = 0;
	}
	free(used);
	free(gcname);
	free(cut);
	for (k = ROM; k <= IBSS; k++)
		free(dcut[k]);
#undef NAME
}

/* The xdata blocks take the first bytes of bss (pass 1 and 2 start the
 * modules' bss after them). */
long ovl_bss(int sect)
{
	return sect == BSS && ovl_ibase >= 0 ? ovl_xsize : 0;
}
