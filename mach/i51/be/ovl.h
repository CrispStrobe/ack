/*
 * i51 back end: static frames (I51-PLAN M3.13, mach/i51/README section
 * 4). Included by be.c before ra.h, which emits the variants.
 *
 * A procedure that would build an EM frame is emitted twice, one after
 * the other: first a static variant, whose locals and arguments live at
 * fixed addresses, then the usual frame variant. Which of the two runs
 * is decided when the program is linked: led reads the whole program,
 * builds its call graph and keeps the static variant of a procedure
 * only if no two activations of it can be live at once (it is in no
 * cycle of the graph, cannot reach a coroutine switch, and is not
 * reachable both from main and from an interrupt handler) and where it
 * makes the image smaller; it deletes the other variant, so the image
 * holds one, and places the static frames so that procedures that can
 * be live together do not share bytes (util/led/ovl.c).
 *
 * The static variant is the procedure's EM rewritten: a local or
 * argument becomes a byte of the procedure's xdata block, ".Ox_<name>"
 * (lol n -> loe .Ox_<name>+k, lal n -> lae ..., ldl -> lde, ...), except
 * the word variables the front end marks as register candidates (mes 3,
 * every access a 2-byte lol/stl/inl/del/zrl at their offset), which go
 * to its idata block ".Oi_<name>" like the pool variables of a frame,
 * and the arguments, which the entry copies from the EM stack into one
 * of the blocks (.sfargi, .sfarg) -- unless the procedure takes an
 * argument's address (varargs): then they stay where the caller pushed
 * them and are reached through the entry SP, which an idata variable of
 * the variant keeps (lor 1 at entry). The code generator handles the
 * idata block as the variable pool at a placeholder address (OVL_FAKE)
 * that the text gets ".Oi_<name>+k" for at the end. The variant has no
 * frame, saves nothing and returns with RET; led makes .Ox_ and .Oi_
 * the blocks' addresses.
 *
 * The text around the two variants tells led where they are:
 *	.OU<n>:		a unit of the call graph starts (every procedure and thunk)
 *	_<name>:	the procedure: its static variant
 *	.OS_<name>:	the static variant (at _<name>)
 *	.OF_<name>:	the frame variant
 *	.OE_<name>:	the end of both
 *	.OX_<name> = xdata bytes, .OI_<name> = idata bytes
 * Deleting [.OS, .OF) leaves _<name> at the frame variant.
 *
 * Not a candidate (the frame variant alone): a procedure that reaches
 * another frame or its own (lxl lxa lpb dch lor 0 str gto rtt, a non-local
 * goto target, a coroutine switch, setjmp), that returns other than 0,
 * 2 or 4 bytes, or whose EM
 * stack is not provably back at its entry depth at every ret (the
 * variant has no frame to cut it back).
 */

#define OVL_FAKE 0x700 /* idata block placeholder: prints as 0x7XY */
#define OVL_IMAX 16    /* idata bytes per procedure */
#define OVL_AMAX 8     /* argument bytes copied into idata */

struct ovl {
	size_t copy;   /* procs[copy] is the static variant, 0: none */
	int orig;      /* in the copy: procs[orig] is the frame variant */
	int nvar;      /* idata variables (slot j at OVL_FAKE + 2j) */
	arith var[OVL_IMAX / 2];
	int nb;        /* byte locals in idata, after the slots: */
	arith bvar[OVL_IMAX]; /* bvar[b] at OVL_FAKE + 2 * nvar + b */
	arith nargs;   /* argument bytes copied at entry */
	int argsi;     /* ... into the idata block (else the xdata one) */
	int argsp;     /* no copy: the arguments stay, reached through the
	                * entry SP, which the idata variable at EM offset sp
	                * keeps (an argument's address is taken: varargs) */
	arith sp;
	arith xsize, isize, argx;
};
static struct ovl* ovls; /* per procs[] index */
static size_t novls;

static int stack_effect(struct e_instr* p, long lc1, long lc2); /* ra.h */

static void ovl_unit(void)
{
	section(0);
	emitf(".OU%d:\n", ++ovl_units);
}

/* A local access of p: its size (lal: 0), or -1 if p is none. */
static int ovl_access(struct e_instr* p)
{
	if (p->em_type != EM_MNEM || p->em_argtype != cst_ptyp)
		return -1;
	switch (p->em_opcode)
	{
		case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
		case op_lil: case op_sil:
			return 2;
		case op_ldl: case op_sdl:
			return 4;
		case op_lal:
			return 0;
	}
	return -1;
}

/* body[i] (lal) is a byte access: loi 1 or sti 1 follows. */
static int ovl_byteop(size_t i, size_t to)
{
	size_t j;
	if (body[i].em_type != EM_MNEM || body[i].em_opcode != op_lal
	    || body[i].em_argtype != cst_ptyp)
		return 0;
	for (j = i + 1; j < to && body[j].em_type == EM_MNEM
	    && (body[j].em_opcode == op_nop || body[j].em_opcode == op_lin
	        || body[j].em_opcode == op_lni); j++)
		;
	return j < to && body[j].em_type == EM_MNEM
	    && (body[j].em_opcode == op_loi || body[j].em_opcode == op_sti)
	    && body[j].em_argtype == cst_ptyp && body[j].em_cst == 1;
}

static int ovl_word(int op)
{
	return op == op_lol || op == op_stl || op == op_inl || op == op_del || op == op_zrl
	    || op == op_lil || op == op_sil;
}

/* Stack effect for the balance check: stack_effect, and the floating
 * point and block instructions it leaves out. */
static int ovl_effect(struct e_instr* p, long lc1, long lc2)
{
	int n = p->em_argtype == cst_ptyp ? (int)p->em_cst : -1;
	switch (p->em_opcode)
	{
		case op_adf: case op_sbf: case op_mlf: case op_dvf:
			return n < 0 ? 0x7fff : -n;
		case op_ngf: case op_fif:
			return n < 0 ? 0x7fff : 0;
		case op_fef:
			return n < 0 ? 0x7fff : 2;
		case op_cmf:
			return n < 0 ? 0x7fff : 2 - 2 * n;
		case op_cif: case op_cuf: case op_cfi: case op_cfu: case op_cff:
		case op_cii: case op_ciu: case op_cui: case op_cuu:
			/* loc from; loc to: a byte takes a word */
			return -4 - (lc1 < 2 ? 2 : (int)lc1) + (lc2 < 2 ? 2 : (int)lc2);
		case op_blm:
			return -4;
		case op_cms:
			return n < 0 ? 0x7fff : 2 - 2 * n;
		case op_inn:
			return n < 0 ? 0x7fff : -n;
		case op_set:
			return n < 0 ? 0x7fff : n - 2;
		case op_asp: /* (asp -n makes room: a temporary) */
			return p->em_argtype == cst_ptyp ? -(int)p->em_cst : 0x7fff;
		case op_lpi:
			return 2;
	}
	return stack_effect(p, lc1, lc2);
}

/*
 * Whether the EM stack is back at its entry depth (plus the result) at
 * every ret of procs[k]: the depth along the code, labels taking it from
 * the branches to them, until nothing changes. Unknown instructions,
 * labels of unknown depth reached by falling through, and disagreeing
 * depths fail. The labels of case tables (con *L in the procedure) take
 * the depth after the csa/csb.
 */
static int ovl_balanced(struct proc* f)
{
	struct { long ilb; int d; } *lab = NULL;
	size_t nlab = 0, i, j;
	int pass, changed = 1, ok = 1;

	for (pass = 0; changed && ok && pass < 16; pass++)
	{
		int d = 0, known = 1;
		long lc1 = 0, lc2 = 0;
		changed = 0;
		for (i = f->from + 1; ok && i + 1 < f->to; i++)
		{
			struct e_instr* p = &body[i];
			long target = -1;
			int after = 0, e;
			if (p->em_type == EM_DEFILB)
			{
				for (j = 0; j < nlab && lab[j].ilb != p->em_ilb; j++)
					;
				if (known)
				{
					if (j < nlab && lab[j].d != d)
						ok = 0;
					else if (j == nlab)
						goto add;
				}
				else if (j < nlab)
				{
					d = lab[j].d;
					known = 1;
				}
				continue;
			add:
				lab = realloc(lab, (nlab + 1) * sizeof *lab);
				if (!lab)
					fatal("out of memory", NULL);
				lab[nlab].ilb = p->em_ilb;
				lab[nlab++].d = d;
				changed = 1;
				continue;
			}
			if (p->em_type == EM_PSEU && (p->em_opcode == ps_con || p->em_opcode == ps_rom)
			    && p->em_argtype == ilb_ptyp)
				continue; /* (case labels: with the csa below) */
			if (p->em_type != EM_MNEM)
				continue;
			if (p->em_opcode == op_loc)
			{
				lc1 = lc2;
				lc2 = p->em_argtype == cst_ptyp ? (long)p->em_cst : 0;
			}
			if (!known)
				continue;
			switch (p->em_opcode)
			{
				case op_bra:
					target = p->em_ilb;
					after = d;
					known = 0;
					break;
				case op_zeq: case op_zne: case op_zlt: case op_zle: case op_zgt: case op_zge:
					d -= 2;
					target = p->em_ilb;
					after = d;
					break;
				case op_beq: case op_bne: case op_blt: case op_ble: case op_bgt: case op_bge:
					d -= 4;
					target = p->em_ilb;
					after = d;
					break;
				case op_ret:
					if (d != (p->em_argtype == cst_ptyp ? (int)p->em_cst : -1))
						ok = 0;
					known = 0;
					break;
				case op_csa: case op_csb:
				{
					/* every instruction label named by data in the
					 * procedure is a target */
					size_t q;
					d -= 4;
					for (q = f->from; q < f->to; q++)
					{
						struct e_instr* c = &body[q];
						long t;
						if (c->em_type != EM_PSEU || c->em_argtype != ilb_ptyp)
							continue;
						t = c->em_ilb;
						for (j = 0; j < nlab && lab[j].ilb != t; j++)
							;
						if (j == nlab)
						{
							lab = realloc(lab, (nlab + 1) * sizeof *lab);
							if (!lab)
								fatal("out of memory", NULL);
							lab[nlab].ilb = t;
							lab[nlab++].d = d;
							changed = 1;
						}
						else if (lab[j].d != d)
							ok = 0;
					}
					known = 0;
					break;
				}
				default:
					e = ovl_effect(p, lc1, lc2);
					if (e == 0x7fff)
						ok = 0;
					d += e;
			}
			if (target >= 0)
			{
				for (j = 0; j < nlab && lab[j].ilb != target; j++)
					;
				if (j == nlab)
				{
					lab = realloc(lab, (nlab + 1) * sizeof *lab);
					if (!lab)
						fatal("out of memory", NULL);
					lab[nlab].ilb = target;
					lab[nlab++].d = after;
					changed = 1;
				}
				else if (lab[j].d != after)
					ok = 0;
			}
		}
	}
	free(lab);
	return ok && !changed;
}

/* Whether procs[k] gets a static variant; fills o. */
static int ovl_ok(struct proc* f, struct ovl* o)
{
	size_t i, j;
	arith args = 0;
	int argsi = 1, nc = 0, m, sz2;
	struct { arith off; long count; int size; } cand[64];
	struct { arith off; long count; } bcand[32];
	int nbc = 0;

	memset(o, 0, sizeof *o);
	if (f->leaf || f->light || f->bare || f->nlocals < 0)
		return 0;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		int sz;
		if (p->em_type == EM_STARTMES && p->em_cst == 11)
			return 0;
		if (p->em_type == EM_STARTMES && p->em_cst == 3)
		{
			arith a[5];
			int na = 0;
			while (i + 1 < f->to && body[i + 1].em_type == EM_MESARG)
			{
				i++;
				if (na < 5)
					a[na] = body[i].em_argtype == cst_ptyp ? body[i].em_cst : -99999;
				na++;
			}
			if (na >= 2 && (a[1] == 2 || a[1] == 4) && a[0] < 0 && a[0] != -99999
			    && nc < 64)
			{
				cand[nc].off = a[0];
				cand[nc].size = (int)a[1];
				cand[nc].count = na >= 4 ? (long)a[3] : 1;
				nc++;
			}
			continue;
		}
		if (p->em_type != EM_MNEM)
			continue;
		switch (p->em_opcode)
		{
			case op_lor:
				/* SP and HP are no frame's (a temporary on the EM
				 * stack: lor 1); LB is */
				if (p->em_argtype != cst_ptyp || p->em_cst == 0)
					return 0;
				break;
			case op_lxl: case op_lxa: case op_lpb: case op_dch: case op_str:
			case op_gto: case op_rtt:
				return 0;
			case op_cal:
				if (!strcmp(p->em_pnam, "topsave") || !strcmp(p->em_pnam, "topload")
				    || !strcmp(p->em_pnam, "top_save") || !strcmp(p->em_pnam, "top_load")
				    || !strcmp(p->em_pnam, "setjmp") || !strcmp(p->em_pnam, "_setjmp"))
					return 0;
				break;
			case op_ret:
				if (p->em_argtype != cst_ptyp
				    || (p->em_cst != 0 && p->em_cst != 2 && p->em_cst != 4))
					return 0;
				break;
		}
		if (ovl_byteop(i, f->to))
		{
			/* a byte, not an address taken: an argument's (in
			 * its word's place) or a byte local's */
			if (p->em_cst >= 0)
			{
				if (p->em_cst + 1 > args)
					args = p->em_cst + 1;
				continue;
			}
			if (p->em_cst < -f->nlocals)
				return 0;
			for (m = 0; m < nbc && bcand[m].off != p->em_cst; m++)
				;
			if (m == nbc && nbc < 32)
			{
				bcand[nbc].off = p->em_cst;
				bcand[nbc++].count = 0;
			}
			if (m < nbc)
				bcand[m].count++;
			continue;
		}
		if ((sz = ovl_access(p)) < 0)
			continue;
		if (p->em_cst >= 0)
		{
			if (p->em_opcode == op_lal)
				o->argsp = 1;
			if (p->em_cst + sz > args)
				args = p->em_cst + sz;
			/* idata takes words, and longs as two words (ovl_build) */
			if ((sz != 2 && (sz != 4 || p->em_opcode == op_lal)) || (p->em_cst & 1))
				argsi = 0;
		}
		else if (p->em_cst < -f->nlocals || p->em_cst + sz > 0)
			return 0;
	}
	args = (args + 1) & ~(arith)1;
	if (args > OVL_AMAX)
		argsi = 0;
	if (!ovl_balanced(f))
		return 0;
	/* the register candidates whose every access is a word at their
	 * offset (as pool_plan) */
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		int sz = ovl_access(p);
		arith q;
		if (sz < 0 || p->em_cst >= 0)
			continue;
		q = p->em_cst;
		/* byte locals: no other access may reach them; an address
		 * taken (an array) may reach any byte above it */
		if (!ovl_byteop(i, f->to))
			for (m = 0; m < nbc; m++)
				if (sz ? bcand[m].off >= q && bcand[m].off < q + sz : bcand[m].off >= q)
					bcand[m].off = -99999;
		for (m = 0; m < nc; m++)
			if (cand[m].size == 4)
			{
				/* a long: ldl and sdl at its offset only (two words) */
				if (!((p->em_opcode == op_ldl || p->em_opcode == op_sdl) && q == cand[m].off)
				    && q > cand[m].off - (sz ? sz : 2) && q < cand[m].off + 4)
					cand[m].off = -99999;
			}
			else if (ovl_word(p->em_opcode) ? q != cand[m].off && q > cand[m].off - 2
			        && q < cand[m].off + 2
			    : q > cand[m].off - (sz ? sz : 2) && q < cand[m].off + 2)
				cand[m].off = -99999;
	}
	if (o->argsp)
	{
		/* below every local: a variable of the variant's own */
		o->sp = -f->nlocals - 2;
		o->var[o->nvar++] = o->sp;
		argsi = 0;
		args = 0;
	}
	o->argsi = argsi;
	o->nargs = args;
	if (argsi)
		for (j = 0; j < (size_t)args / 2; j++)
			o->var[o->nvar++] = (arith)(2 * j);
	/* the words first, then the longs in what is left (a long takes
	 * two adjacent slots, ovl_build) */
	for (sz2 = 2; sz2 <= 4; sz2 += 2)
	while (2 * o->nvar + sz2 <= OVL_IMAX)
	{
		int best = -1;
		for (m = 0; m < nc; m++)
			if (cand[m].off != -99999 && cand[m].size == sz2
			    && (best < 0 || cand[m].count > cand[best].count))
				best = m;
		if (best < 0)
			break;
		o->var[o->nvar++] = cand[best].off;
		if (cand[best].size == 4) /* a long: two words, ovl_build */
			o->var[o->nvar++] = cand[best].off + 2;
		cand[best].off = -99999;
	}
	o->isize = 2 * o->nvar;
	/* then the byte locals, while they fit */
	while (o->isize < OVL_IMAX)
	{
		int best = -1;
		for (m = 0; m < nbc; m++)
			if (bcand[m].off != -99999 && (best < 0 || bcand[m].count > bcand[best].count))
				best = m;
		if (best < 0)
			break;
		o->bvar[o->nb++] = bcand[best].off;
		bcand[best].off = -99999;
		o->isize++;
	}
	/* xdata: the other locals, then (unless in idata) the arguments */
	o->xsize = f->nlocals;
	for (m = 0; m < o->nvar; m++)
		if (o->var[m] < 0 && o->var[m] >= -f->nlocals)
			o->xsize -= 2;
	o->argx = o->xsize;
	if (!argsi)
		o->xsize += args;
	return 1;
}

/* The idata slot of EM offset n in the static variant o, or -1. */
static int ovl_slot(struct ovl* o, arith n)
{
	int j;
	for (j = 0; j < o->nvar; j++)
		if (o->var[j] == n)
			return j;
	return -1;
}

/* The xdata block offset of EM offset n (not an idata variable). */
static arith ovl_xoff(struct proc* f, struct ovl* o, arith n)
{
	arith x;
	int j;
	if (n >= 0)
		return o->argx + n;
	x = n + f->nlocals;
	for (j = 0; j < o->nvar; j++)
		if (o->var[j] < n && o->var[j] >= -f->nlocals)
			x -= 2;
	return x;
}

static char* ovl_name(const char* pfx, const char* pnam)
{
	char* s = malloc(strlen(pfx) + strlen(pnam) + 1);
	if (!s)
		fatal("out of memory", NULL);
	strcpy(s, pfx);
	strcat(s, pnam);
	return s;
}

static void ovl_append(struct e_instr* p, arith hol)
{
	if (nbody == maxbody)
	{
		maxbody = maxbody ? 2 * maxbody : 256;
		body = realloc(body, maxbody * sizeof(*body));
		bodyhol = realloc(bodyhol, maxbody * sizeof(*bodyhol));
		if (!body || !bodyhol)
			fatal("out of memory", NULL);
	}
	bodyhol[nbody] = hol;
	body[nbody++] = *p;
}

/* p with its local operand on the static frame: op on .Ox_<name>+k. */
static void ovl_sym(struct e_instr* p, int op, const char* xname, arith off)
{
	p->em_opcode = op;
	p->em_argtype = sof_ptyp;
	p->em_dnam = (char*)xname;
	p->em_off = off;
}

/* Append "op cst" (argtype cst) after the model q. */
static void ovl_op(struct e_instr* q, int op, arith cst, arith hol)
{
	struct e_instr p = *q;
	p.em_type = EM_MNEM;
	p.em_opcode = op;
	p.em_argtype = cst_ptyp;
	p.em_cst = cst;
	ovl_append(&p, hol);
}

/* An argument access p in place (argsp): the address is the saved
 * entry SP plus the offset. */
static void ovl_inplace(struct ovl* o, struct e_instr* p, arith hol)
{
	arith k = p->em_cst;
	int op = p->em_opcode;
#define ADDR() (ovl_op(p, op_lol, o->sp, hol), k ? ovl_op(p, op_adp, k, hol) : (void)0)
	switch (op)
	{
		case op_lal: ADDR(); break;
		case op_lol: ADDR(); ovl_op(p, op_loi, 2, hol); break;
		case op_ldl: ADDR(); ovl_op(p, op_loi, 4, hol); break;
		case op_stl: ADDR(); ovl_op(p, op_sti, 2, hol); break;
		case op_sdl: ADDR(); ovl_op(p, op_sti, 4, hol); break;
		case op_lil: ADDR(); ovl_op(p, op_loi, 2, hol); ovl_op(p, op_loi, 2, hol); break;
		case op_sil: ADDR(); ovl_op(p, op_loi, 2, hol); ovl_op(p, op_sti, 2, hol); break;
		case op_zrl: ovl_op(p, op_loc, 0, hol); ADDR(); ovl_op(p, op_sti, 2, hol); break;
		case op_inl: case op_del:
			ADDR();
			ovl_op(p, op_loi, 2, hol);
			ovl_op(p, op_loc, 1, hol);
			ovl_op(p, op == op_inl ? op_adi : op_sbi, 2, hol);
			ADDR();
			ovl_op(p, op_sti, 2, hol);
			break;
	}
#undef ADDR
}

/* Append the static variant of procs[k] to body and procs. */
static void ovl_build(size_t k, struct ovl* o)
{
	struct proc* f = &procs[k];
	size_t from = nbody, i, n = f->to;
	char* xname = ovl_name(".Ox_", f->name);
	char* iname = ovl_name(".Oi_", f->name);
	struct e_instr q;

	for (i = f->from; i < n; i++)
	{
		struct e_instr p = body[i];
		arith hol = bodyhol[i];
		int sz, m;
		if (i == f->from || i + 1 == n)
		{
			ovl_append(&p, hol); /* pro and end */
			if (i == f->from && o->argsp)
			{
				/* the entry SP: where the arguments are */
				ovl_op(&p, op_lor, 1, hol);
				ovl_op(&p, op_stl, o->sp, hol);
			}
			continue;
		}
		if (p.em_type != EM_MNEM && p.em_type != EM_DEFILB)
			continue; /* data and messages: the frame variant has them */
		if (o->argsp && (sz = ovl_access(&p)) >= 0 && p.em_cst >= 0)
		{
			ovl_inplace(o, &p, hol);
			continue;
		}
		if (ovl_byteop(i, n))
		{
			/* a byte in the idata block: loe/ste of one byte */
			int b = -1, m;
			if (p.em_cst >= 0)
			{
				if (o->argsi && (m = ovl_slot(o, p.em_cst & ~(arith)1)) >= 0)
					b = 2 * m + (int)(p.em_cst & 1);
			}
			else
				for (m = 0; m < o->nb; m++)
					if (o->bvar[m] == p.em_cst)
						b = 2 * o->nvar + m;
			if (b >= 0)
			{
				size_t j = i + 1;
				while (body[j].em_opcode != op_loi && body[j].em_opcode != op_sti)
					j++;
				ovl_sym(&p, body[j].em_opcode == op_loi ? op_loe : op_ste, iname, b);
				p.em_off |= IDBYTE;
				ovl_append(&p, hol);
				i = j;
				continue;
			}
		}
		if ((sz = ovl_access(&p)) == 4 && (m = ovl_slot(o, p.em_cst)) >= 0
		    && ovl_slot(o, p.em_cst + 2) == m + 1)
		{
			/* a 4-byte argument or local in two adjacent words of
			 * the idata block: lde/sde of the block (ra.h) */
			ovl_sym(&p, p.em_opcode == op_ldl ? op_lde : op_sde, iname, 2 * m);
			ovl_append(&p, hol);
			continue;
		}
		if ((sz = ovl_access(&p)) >= 0 && ovl_slot(o, p.em_cst) < 0)
		{
			arith x = ovl_xoff(f, o, p.em_cst);
			switch (p.em_opcode)
			{
				case op_lol: ovl_sym(&p, op_loe, xname, x); break;
				case op_stl: ovl_sym(&p, op_ste, xname, x); break;
				case op_inl: ovl_sym(&p, op_ine, xname, x); break;
				case op_del: ovl_sym(&p, op_dee, xname, x); break;
				case op_zrl: ovl_sym(&p, op_zre, xname, x); break;
				case op_ldl: ovl_sym(&p, op_lde, xname, x); break;
				case op_sdl: ovl_sym(&p, op_sde, xname, x); break;
				case op_lal: ovl_sym(&p, op_lae, xname, x); break;
				case op_lil: case op_sil:
					/* the pointer, then loi/sti through it */
					q = p;
					q.em_opcode = p.em_opcode == op_lil ? op_loi : op_sti;
					q.em_cst = 2;
					ovl_sym(&p, op_loe, xname, x);
					ovl_append(&p, hol);
					p = q;
					break;
			}
		}
		else if (sz >= 0 && (p.em_opcode == op_lil || p.em_opcode == op_sil))
		{
			/* a pointer in an idata variable: lol, then loi/sti */
			q = p;
			p.em_opcode = op_lol;
			ovl_append(&p, hol);
			q.em_opcode = q.em_opcode == op_lil ? op_loi : op_sti;
			q.em_cst = 2;
			p = q;
		}
		ovl_append(&p, hol);
	}
	procs = realloc(procs, (nprocs + 1) * sizeof(*procs));
	if (!procs)
		fatal("out of memory", NULL);
	f = &procs[k];
	procs[nprocs] = *f;
	procs[nprocs].from = from;
	procs[nprocs].to = nbody;
	procs[nprocs].leaf = procs[nprocs].regarg = 0;
	procs[nprocs].light = procs[nprocs].bare = 0;
	o->copy = nprocs;
	nprocs++;
}

/* Decide and build the static variants (after ra_analyse). */
static void ovl_plan(void)
{
	size_t k, n = nprocs;
	const char* e = getenv("I51_OVL");
	const char* ra = getenv("I51_RA");

	ovls = calloc(2 * n + 1, sizeof *ovls);
	novls = 2 * n + 1;
	if (!ovls)
		fatal("out of memory", NULL);
	if ((e && !atoi(e)) || (ra ? atoi(ra) : 2) < 2)
		return;
	for (k = 0; k < n; k++)
	{
		struct ovl o;
		if (!ovl_ok(&procs[k], &o))
			continue;
		ovl_build(k, &o);
		o.orig = (int)k;
		ovls[k] = o;
		ovls[o.copy] = o;
	}
}

/* Whether procs[k] is a static variant. */
static int ovl_static(size_t k)
{
	return k < novls && ovls[k].copy && ovls[k].copy == k;
}

/* The entry of a static variant, after its label: the markers, and the
 * arguments from the EM stack into their block. */
static void ovl_prologue(struct proc* f, struct e_instr* p)
{
	struct ovl* o = &ovls[f - procs];
	procno++;
	section(0);
	struct proc* g = &procs[o->orig];
	isr_stub(p->em_pnam);
	if (g->exp && g->rkind == RK_VAR)
	{
		/* M3.24: the EM entry loads the arguments, the register entry
		 * stores them into the block */
		int i;
		if (g->rn == 4)
			r2_adapter(p->em_pnam);
		if (g->rn == 6)
			r6_adapters(p->em_pnam);
		emitf("_%s:\n.OS_%s:\n", p->em_pnam, p->em_pnam);
		sarg_inline(g->rn);
		if (g->rn == 2)
			emitf(".R2_%s:\n", p->em_pnam);
		if (g->rn <= 4)
			emitf(".R4_%s:\n", p->em_pnam);
		emitf(".R6_%s:\n", p->em_pnam);
		hasnloc = 1;
		if (o->argsi) /* bytes 0..5 from R6 R7 R4 R5 R2 R3 */
			for (i = 0; i < g->rn; i++)
				emitf("\tmov 0x%03x,r%d\n", OVL_FAKE + i, i < 2 ? 6 + i : i < 4 ? 2 + i : i - 2);
		else
			emitf("\tmov dptr,#.Ox_%s+%d\n\tlcall .xarg%d\n", p->em_pnam, (int)o->argx, g->rn);
		return;
	}
	proc_entry(p->em_pnam);
	emitf(".OS_%s:\n", p->em_pnam);
	hasnloc = 1;
	if (!o->nargs)
		return;
	if (o->argsi)
		emitf("\tmov r0,#0x%03x\n\tmov r2,#%d\n\tlcall .sfargi\n", OVL_FAKE, (int)o->nargs);
	else
		emitf("\tmov dptr,#.Ox_%s+%d\n\tmov r2,#%d\n\tlcall .sfarg\n", p->em_pnam,
		    (int)o->argx, (int)o->nargs);
}

/* "mov 0xD[+d],0xS[+s]": dst D + d, src S + s (a byte local in idata
 * is read as "0x7XY+0", ra.h). */
static int ovl_movdd(const char* line, unsigned* dst, unsigned* src)
{
	unsigned d, s, d2 = 0, s2 = 0;
	int n = 0;
	const char* c;
	if (sscanf(line, "\tmov 0x%x%n", &d, &n) != 1)
		return 0;
	c = line + n;
	if (*c == '+')
	{
		if (sscanf(c, "+%u%n", &d2, &n) != 1)
			return 0;
		c += n;
	}
	if (sscanf(c, ",0x%x%n", &s, &n) != 1)
		return 0;
	c += n;
	if (*c == '+')
	{
		if (sscanf(c, "+%u%n", &s2, &n) != 1)
			return 0;
		c += n;
	}
	if (*c && *c != '\t')
		return 0;
	*dst = d + d2;
	*src = s + s2;
	return 1;
}

/* The idata placeholders of a static variant's text become its block:
 * 0x7XY -> .Oi_<name>+XY. "mov dir,dir" with both in the block has two
 * undefined names, one more than an instruction may have (the
 * assembler): its bytes go out as data, a relocation each. */
static void ovl_fix(char* text, const char* name)
{
	char* line = text;
	while (*line)
	{
		char* end = strchr(line, '\n');
		char* s;
		unsigned dst, src;
		int n = 0;
		if (end)
			*end = 0;
		if (ovl_movdd(line, &dst, &src)
		    && dst >= OVL_FAKE && dst < OVL_FAKE + 0x100 && src >= OVL_FAKE && src < OVL_FAKE + 0x100)
			emitf("\t.data1 0x85,.Oi_%s+%u,.Oi_%s+%u\n", name, src - OVL_FAKE, name,
			    dst - OVL_FAKE);
		else
		{
			for (s = line; *s; s++)
			{
				char* e;
				long v;
				if (s[0] != '0' || s[1] != 'x' || s[2] != '7'
				    || (s > line && (isalnum((unsigned char)s[-1]) || s[-1] == '_' || s[-1] == '.')))
					continue;
				v = strtol(s, &e, 16);
				if (e - s != 5 || isalnum((unsigned char)*e) || v < OVL_FAKE || v >= OVL_FAKE + 0x100)
					continue;
				emitf("%.*s.Oi_%s+%ld", (int)(s - line), line, name, v - OVL_FAKE);
				line = e;
				s = e - 1;
			}
			emitf("%s\n", line);
		}
		if (!end)
			break;
		line = end + 1;
	}
}
