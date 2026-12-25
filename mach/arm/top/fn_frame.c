/* ARM frame elimination, stack drops, shortening, switches, and tail sharing. */
#include "fn_internal.h"

static bool has(const struct line *l, int r)
{
	int i;

	for (i = 1; i < l->nregs; i++)
		if (l->reg[i] == r)
			return true;
	return false;
}

/* STMFD R12<,{..,R13,R14} : ADD R13,R12,#n, or
 * STMFD R12<,{R13,R14} : MOV R13,R12 : SUB R12,R12,#n : STMFD R12<,{..} */
bool armfn_prologue(struct frame *f)
{
	int i, k;
	long long n;

	f->saved = 0;
	f->locals = 0;
	if (armfn_nlines < 3 || armfn_line[0].kind != PUSH || !has(&armfn_line[0], FP) || !has(&armfn_line[0], LR))
		return false;
	for (k = 1; k < armfn_line[0].nregs; k++)
		if (armfn_line[0].reg[k] < SP)
			f->saved |= BIT(armfn_line[0].reg[k]);
	n = 4 * (armfn_line[0].nregs - 3);
	i = 1;
	if (armfn_line[0].nregs == 3) {
		if (!armfn_is(&armfn_line[1], "MOV", 2) || armfn_line[1].reg[0] != FP || armfn_line[1].reg[1] != SP)
			return false;
	} else {
		if (!armfn_is(&armfn_line[1], "ADD", 2) || armfn_line[1].reg[0] != FP || armfn_line[1].reg[1] != SP
		    || !armfn_number(&armfn_line[1], &f->locals) || f->locals != n)
			return false;
		f->locals = 0;
	}
	i = 2;
	if (armfn_is(&armfn_line[i], "SUB", 2) && armfn_line[i].reg[0] == SP && armfn_line[i].reg[1] == SP) {
		if (!armfn_number(&armfn_line[i], &f->locals))
			return false;
		i++;
		if (f->saved == 0 && i < armfn_nlines && armfn_line[i].kind == PUSH) {
			for (k = 1; k < armfn_line[i].nregs; k++)
				f->saved |= BIT(armfn_line[i].reg[k]);
			if (f->saved & ~SAVED)
				f->saved = 0;
			else
				i++;
		}
	}
	f->body = i;
	return (f->saved & ~SAVED) == 0;
}

/* Lines of the epilogue that ends in line i */
static int epilogue(int i, const struct frame *f)
{
	int k;
	unsigned regs = 0;

	for (k = 1; k < armfn_line[i].nregs; k++)
		regs |= BIT(armfn_line[i].reg[k]);
	if (regs == (f->saved | BIT(FP) | BIT(PC)) && f->saved != 0)
		return 1;
	if (regs != (BIT(FP) | BIT(PC)) || i < 2 || !armfn_is(&armfn_line[i - 1], "MOV", 2)
	    || armfn_line[i - 1].reg[0] != SP || armfn_line[i - 1].reg[1] != FP)
		return 0;
	if (f->saved == 0)
		return 2;
	if (armfn_line[i - 2].kind != POP)
		return 0;
	for (k = 1, regs = 0; k < armfn_line[i - 2].nregs; k++)
		regs |= BIT(armfn_line[i - 2].reg[k]);
	return regs == f->saved ? 3 : 0;
}

/* Give the function another list of registers to save. */
void armfn_save_registers(struct frame *f, unsigned saved)
{
	if (saved != f->saved)
		armfn_new_frame(f, f->locals, saved);
}

/* The same, and with this number of bytes for local variables */
void armfn_new_frame(struct frame *f, long long locals, unsigned saved)
{
	int i, n, regs = 0;
	unsigned r;
	char s[2 * MAXTEXT];

	f->locals = locals;
	for (r = saved; r != 0; r &= r - 1)
		regs++;
	for (i = armfn_nlines - 1; i >= f->body; i--) {
		if (armfn_line[i].kind != RETURN)
			continue;
		for (n = epilogue(i, f); n > 0; n--)
			armfn_erase(i--);
		i++;
		n = i;
		if (saved != 0) {
			strcpy(s, "LDMFD R12<,{");
			armfn_list(s + strlen(s), f->locals == 0 ? saved | BIT(FP) | BIT(PC) : saved);
			n = armfn_put(n, s);
		}
		if (saved == 0 || f->locals != 0) {
			n = armfn_put(n, "MOV R12,R13");
			armfn_put(n, "LDMFD R12<,{R13,R15}");
		}
	}
	for (i = 0; i < f->body; i++)
		armfn_erase(0);
	if (f->locals == 0 && saved != 0) {
		strcpy(s, "STMFD R12<,{");
		armfn_list(s + strlen(s), saved | BIT(FP) | BIT(LR));
		i = armfn_put(0, s);
		sprintf(s, "ADD R13,R12,#%d", 4 * regs);
		i = armfn_put(i, s);
	} else {
		i = armfn_put(0, "STMFD R12<,{R13,R14}");
		i = armfn_put(i, "MOV R13,R12");
		if (f->locals != 0) {
			sprintf(s, "SUB R12,R12,#%lld", f->locals);
			i = armfn_put(i, s);
		}
		if (saved != 0) {
			strcpy(s, "STMFD R12<,{");
			armfn_list(s + strlen(s), saved);
			i = armfn_put(i, s);
		}
	}
	f->body = i;
	f->saved = saved;
	armfn_analyze();
}

/* A loop without calls */
bool armfn_has_loop(void)
{
	int i, k;

	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == BRANCH && armfn_line[i].to < i) {
			for (k = armfn_line[i].to; k < i && armfn_line[k].kind != CALL; k++)
				;
			if (k == i)
				return true;
		}
	return false;
}

/* The bytes that a routine takes from the stack, or -1 */
static int pops(const char *name)
{
	/* two operands with the size at the end, and conversions with both sizes */
	static const char *const two[] = {
		".mli", ".mlu", ".dvi", ".dvu", ".rmi", ".rmu",
		".adf", ".sbf", ".mlf", ".dvf", ".cmf", 0
	};
	static const char *const one[] = {
		".cff", ".cif", ".cuf", ".cfi", ".cfu", 0
	};
	int i;

	if (strcmp(name, "_Csa") == 0 || strcmp(name, "_Csb") == 0)
		return 8;
	if (strcmp(name, "_Csa8") == 0 || strcmp(name, "_Csb8") == 0)
		return 12;
	if (*name != '.' || armfn_register_words(name) != 0)
		return 0;	/* C: the caller takes them */
	if (strcmp(name, ".cai") == 0)
		return 4;
	if (strcmp(name, ".dvi") == 0 || strcmp(name, ".dvu") == 0)
		return 8;
	for (i = 0; two[i] != 0; i++)
		if (strncmp(name, two[i], 4) == 0 && (name[4] == '4' || name[4] == '8')
		    && name[5] == '\0')
			return 2 * (name[4] - '0');
	for (i = 0; one[i] != 0; i++)
		if (strncmp(name, one[i], 4) == 0)
			return name[4] - '0';
	return -1;
}

/* Find for each line how many bytes are on the stack below the frame. */
static bool depths(const struct frame *f, int *depth)
{
	int i, d = 0, next;
	long long n;
	bool again, known;

	for (i = 0; i < armfn_nlines; i++)
		depth[i] = -1;
	depth[f->body] = 0;
	do {
		again = false;
		known = false;
		for (i = f->body; i < armfn_nlines; i++) {
			const struct line *l = &armfn_line[i];

			if (known) {
				if (depth[i] >= 0 && depth[i] != d)
					return false;
				depth[i] = d;
			} else if (depth[i] < 0)
				continue;
			known = true;
			d = next = depth[i];
			if (l->kind == RETURN) {
				known = false;
				continue;
			}
			/* in an epilogue */
			if ((l->kind == POP && i + 2 < armfn_nlines && armfn_line[i + 2].kind == RETURN
				&& epilogue(i + 2, f) == 3)
			    || (i + 1 < armfn_nlines && armfn_line[i + 1].kind == RETURN
				&& epilogue(i + 1, f) >= 2))
				continue;
			if (l->kind == PUSH)
				next += 4 * (l->nregs - 1);
			else if (l->kind == POP)
				next -= 4 * (l->nregs - 1);
			else if (l->kind == CALL) {
				if (pops(l->target) < 0)
					return false;
				next -= pops(l->target);
			} else if (l->defs & BIT(SP)) {
				if (!armfn_is(l, "ADD", 2) || l->reg[1] != SP || !armfn_number(l, &n)
				    || n < 0 || n % 4 != 0)
					return false;
				next -= n;
			}
			if (next < 0)
				return false;
			d = next;
			if (l->kind == BRANCH) {
				if (depth[l->to] < 0) {
					depth[l->to] = d;
					if (l->to < i)
						again = true;
				} else if (depth[l->to] != d)
					return false;
				known = l->conditional;
			}
		}
	} while (again);
	return true;
}

/* Can registers be restored from the stack pointer at each return? Without
 * saved registers, arguments of a call can still be on the stack. */
bool armfn_balanced(const struct frame *f)
{
	int i, n, *depth = malloc((armfn_nlines + 1) * sizeof *depth);
	bool good = depth != 0 && (f->saved != 0 || depths(f, depth));

	for (i = f->body; good && i < armfn_nlines; i++)
		if (armfn_line[i].kind == RETURN) {
			n = epilogue(i, f);
			if (n == 0 || (f->saved == 0 && depth[i - n + 1] > 0))
				good = false;
		}
	free(depth);
	return good;
}

/* Can register to take the place of r? A list must stay in order. */
static bool in_order(const struct frame *f, int r, int to)
{
	int i, k, a, b;

	for (i = f->body; i < armfn_nlines; i++)
		if (armfn_line[i].kind == PUSH || armfn_line[i].kind == POP)
			for (k = 2; k < armfn_line[i].nregs; k++) {
				a = armfn_line[i].reg[k - 1];
				b = armfn_line[i].reg[k];
				if ((a == r || b == r)
				    && (a < b) != ((a == r ? to : a) < (b == r ? to : b)))
					return false;
			}
	return true;
}

/* The address of a variable or parameter: ADD or SUB Rd,R13,#n */
static bool frame_address(const struct line *l, long long *offset)
{
	/* LR can take the place of a saved register */
	if ((!armfn_is(l, "ADD", 2) && !armfn_is(l, "SUB", 2)) || l->reg[1] != FP
	    || (l->reg[0] >= SP && l->reg[0] != LR) || !armfn_number(l, offset))
		return false;
	if (l->text[0] == 'S')
		*offset = -*offset;
	return true;
}


void armfn_small_frame(struct frame *f)
{
	static const int order[] = { 3, 2, 1, 8, 0, 14 };
	int i, k, n, r, *depth = 0;
	unsigned used = 0, keep;
	bool frame = false, negative = false, leaf = true;
	long long offset, moved, limit;
	char s[2 * MAXTEXT];

	for (i = f->body; i < armfn_nlines; i++) {
		if (armfn_line[i].kind == CALL)
			leaf = false;
		if (armfn_line[i].kind == RETURN && epilogue(i, f) == 0)
			return;
	}
	for (i = f->body; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];

		/* the epilogue is not part of the body */
		for (n = 0; n < 3 && i + n < armfn_nlines; n++)
			if (armfn_line[i + n].kind == RETURN && epilogue(i + n, f) == n + 1)
				break;
		if (n < 3 && i + n < armfn_nlines) {
			i += n;
			continue;
		}
		for (k = 0; k < l->nregs; k++) {
			used |= BIT(l->reg[k]);
			if (l->reg[k] == SP && l->kind != PUSH && l->kind != POP
			    && (l->kind != STORE || k == 0) && (l->kind != LOAD || k == 0)
			    && !(l->defs & BIT(SP)))
				frame = true;	/* its value is used */
			if (l->reg[k] == FP) {
				char *p = strchr(l->text, '[');

				/* only [R13,#n], and its address */
				if (frame_address(l, &offset)) {
					if (offset < 0)
						negative = true;
				} else if (p == 0 || p[1] != k + 1 || strncmp(p + 2, ",#", 2) != 0
				    || (l->kind != LOAD && l->kind != STORE)
				    || p[strlen(p) - 1] != ']')
					frame = true;
				else if (atoll(p + 4) < 0)
					negative = true;
			}
		}
	}

	/* registers that need not be saved */
	keep = f->saved;
	for (r = 4; r <= 10; r++) {
		if (!(keep & BIT(r)))
			continue;
		if (used & BIT(r)) {
			if (!leaf)
				continue;
			for (n = 0; n < 6; n++)
				if (!(used & BIT(order[n])) && in_order(f, r, order[n]))
					break;
			if (n == 6)
				continue;
			for (i = f->body; i < armfn_nlines; i++) {
				for (k = 0; k < armfn_line[i].nregs; k++)
					if (armfn_line[i].reg[k] == r && armfn_line[i].kind != RETURN
					    && !(armfn_line[i].kind == POP && i + 2 < armfn_nlines
						&& armfn_line[i + 2].kind == RETURN
						&& epilogue(i + 2, f) == 3))
						armfn_line[i].reg[k] = order[n];
				armfn_masks(&armfn_line[i]);
			}
			used |= BIT(order[n]);
		}
		keep &= ~BIT(r);
	}
	armfn_analyze();
	armfn_save_registers(f, keep);
	if (frame)
		return;

	/* no frame pointer: find the parameters from the stack pointer */
	depth = malloc((armfn_nlines + 1) * sizeof *depth);
	if (depth == 0 || !depths(f, depth)) {
		free(depth);
		return;
	}
	keep = f->saved;
	if (keep != 0 || !leaf || (used & BIT(LR)))
		keep |= BIT(LR);
	moved = -8;
	for (r = 0; r < 16; r++)
		if (keep & BIT(r))
			moved += 4;
	/* The registers were below the variables. Now they are above them. */
	for (i = f->body; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];
		char *p = strchr(l->text, '[');

		if (depth[i] >= 0 && frame_address(l, &offset)) {
			/* one instruction must be able to add it */
			offset += (offset < 0 ? 0 : moved) + (negative ? f->locals : 0) + depth[i];
			if (offset < 0 || (offset > 255 && (offset % 4 != 0 || offset > 1020))) {
				free(depth);
				return;
			}
			continue;
		}
		if (depth[i] < 0 || (l->kind != LOAD && l->kind != STORE) || p == 0
		    || !(l->uses & BIT(FP)))
			continue;
		offset = atoll(p + 4);
		limit = l->text[3] == ' ' || l->text[3] == '.' ? 4000 : 250;
		if (offset + (offset < 0 ? 0 : moved) + f->locals + depth[i] > limit) {
			free(depth);
			return;
		}
	}
	for (i = armfn_nlines - 1; i >= f->body; i--) {
		struct line *l = &armfn_line[i];
		long long drop;

		if (l->kind == RETURN) {
			int d;

			n = epilogue(i, f);
			d = depth[i - n + 1];
			while (--n > 0)
				armfn_erase(i--);
			drop = (negative ? f->locals : 0) + (d > 0 ? d : 0);
			if (keep != 0) {
				strcpy(s, "LDMFD R12<,{");
				armfn_list(s + strlen(s), (keep & ~BIT(LR)) | BIT(PC));
				armfn_set(&armfn_line[i], s);
			} else {
				memset(&armfn_line[i], 0, sizeof *armfn_line);
				armfn_line[i].kind = RETURN;
				armfn_line[i].to = -1;
				strcpy(armfn_line[i].text, "MOV R15,R14");
				armfn_masks(&armfn_line[i]);
			}
			if (drop != 0) {
				sprintf(s, "ADD R12,R12,#%lld", drop);
				armfn_insert(i, s);
			}
			continue;
		}
		if (frame_address(l, &offset)) {
			offset += (negative ? f->locals : 0) + (offset < 0 ? 0 : moved)
			    + (depth[i] > 0 ? depth[i] : 0);
			sprintf(s, offset == 0 ? "MOV R%d,R12" : "ADD R%d,R12,#%lld",
			    l->reg[0], offset);
			armfn_set(l, s);
			continue;
		}
		for (k = 0; k < l->nregs; k++)
			if (l->reg[k] == FP) {
				char *p = strchr(l->text, '[');

				offset = atoll(p + 4);
				offset += (negative ? f->locals : 0) + (offset < 0 ? 0 : moved)
				    + (depth[i] > 0 ? depth[i] : 0);
				l->reg[k] = SP;
				if (offset == 0)
					strcpy(p + 2, "]");
				else
					sprintf(p + 2, ",#%lld]", offset);
				armfn_masks(l);
			}
	}
	free(depth);
	for (i = 0; i < f->body; i++)
		armfn_erase(0);
	i = 0;
	if (keep != 0) {
		strcpy(s, "STMFD R12<,{");
		armfn_list(s + strlen(s), keep);
		i = armfn_put(i, s);
	}
	if (negative && f->locals != 0) {
		sprintf(s, "SUB R12,R12,#%lld", f->locals);
		i = armfn_put(i, s);
	}
	f->body = i;
	armfn_analyze();
}

/* ADD R12,R12,#n takes arguments of a call from the stack. Do it together with
 * the next one, or just before a push of n bytes. */
static bool drops(const struct line *l, long long *n)
{
	return armfn_is(l, "ADD", 2) && l->reg[0] == SP && l->reg[1] == SP
	    && armfn_number(l, n) && *n >= 0 && *n % 4 == 0;
}

void armfn_drop_later(const struct frame *f)
{
	int i, k, j, *under;
	bool alone;
	long long n, m, depth;
	char s[2 * MAXTEXT];

	for (i = f->body; i < armfn_nlines; i++) {
		if (!drops(&armfn_line[i], &n))
			continue;
		/* Is there anything under what it drops? That can be an argument
		 * of the next call. */
		under = malloc((armfn_nlines + 1) * sizeof *under);
		alone = under != 0 && armfn_analyze() && depths(f, under) && under[i] == n;
		free(under);
		depth = 0;
		for (k = i + 1; k < armfn_nlines; k++) {
			struct line *l = &armfn_line[k];

			if (l->kind == LABEL || l->kind == BRANCH || l->kind == RETURN)
				break;
			if (l->kind == PUSH) {
				m = 4 * (l->nregs - 1);
				for (j = 1; j < l->nregs; j++)
					if (l->reg[j] == SP)
						break;
				if (j < l->nregs)
					break;
				if (depth == 0 && m == n) {
					armfn_print(&armfn_line[i], s);
					armfn_insert(k, s);
					armfn_erase(i);
					break;
				}
				depth += m;
			} else if (l->kind == POP) {
				depth -= 4 * (l->nregs - 1);
			} else if (l->kind == CALL) {
				if (pops(l->target) < 0 || (pops(l->target) == 0 && !alone))
					break;
				depth -= pops(l->target);
			} else if (drops(l, &m)) {
				depth -= m;
				if (depth == 0 || depth == -m) {
					if (n + m > 255)
						break;
					sprintf(s, "ADD R12,R12,#%lld", n + m);
					armfn_set(l, s);
					armfn_erase(i--);
					break;
				}
			} else if ((l->uses | l->defs) & BIT(SP)) {
				/* an argument that was pushed after the ADD */
				char *p = strchr(l->text, '[');

				if ((l->kind != LOAD && l->kind != STORE) || p == 0
				    || l->nregs != 2 || l->reg[0] == SP || strchr(p, '<') != 0)
					break;
				m = p[2] == ']' ? 0 : strncmp(p + 2, ",#", 2) == 0
				    && p[strlen(p) - 1] == ']' ? atoll(p + 4) : -1;
				if (m < 0 || m >= depth)
					break;
			}
			if (depth < 0)
				break;
		}
	}
	armfn_analyze();
}

/* The function does not change after this, so what parse() does not know can
 * be used. */
static void literal(struct line *l, const char *s)
{
	strcpy(l->text, s);
	l->nregs = 0;
}

/* The flags of CMP R,#0 in line i can come from the instruction before it.
 * C and V differ, so LT becomes MI, GE becomes PL, and GT and LE need the
 * comparison. */
static bool flags_of_result(int i)
{
	static const char *const operations[] = {
		"MOV", "MVN", "ADD", "SUB", "RSB", "AND", "ORR", "EOR", "BIC", 0
	};
	struct line *a = &armfn_line[i - 1];
	char s[2 * MAXTEXT], t[2 * MAXTEXT + 16], op[4], *p;
	int k, pass;
	long long n;

	memcpy(op, a->text, 3);
	op[3] = '\0';
	if (a->kind != ALU || !armfn_computes(a) || a->reg[0] != armfn_line[i].reg[0]
	    || a->text[3] != ' ' || armfn_find(op, operations) < 0)
		return false;
	/* The assembler can use a load for another constant. */
	if (armfn_number(a, &n) && (n < 0 || n > 255))
		return false;
	for (pass = 0; pass < 2; pass++)
		for (k = i + 1; k < armfn_nlines; k++) {
			struct line *l = &armfn_line[k];

			if (l->uses & FLAGS) {
				if (!l->conditional)
					return false;
				armfn_print(l, s);
				p = l->kind == BRANCH ? s + 1 : strchr(s, '.') + 1;
				if (strncmp(p, "LT", 2) == 0)
					memcpy(p, "MI", 2);
				else if (strncmp(p, "GE", 2) == 0)
					memcpy(p, "PL", 2);
				else if (strncmp(p, "EQ", 2) != 0 && strncmp(p, "NE", 2) != 0)
					return false;
				if (pass == 1) {
					int to = l->to;
					unsigned live = l->live;

					armfn_set(l, s);
					l->to = to;
					l->live = live;
				}
			}
			if ((l->defs & FLAGS) && !l->conditional)
				break;
			if (!(l->live & FLAGS))
				break;
			if (l->kind == BRANCH || l->kind == LABEL || l->kind == RETURN)
				return false;
		}
	armfn_print(a, s);
	snprintf(t, sizeof t, "%s.S%s", op, s + 3);
	armfn_set(a, t);
	return true;
}

/* [Rn] of a word or a byte, and not Rn itself */
static bool plain_access(const struct line *l)
{
	return (l->kind == LOAD || l->kind == STORE) && l->nregs == 2 && !l->conditional
	    && l->reg[0] != l->reg[1] && l->reg[1] != SP
	    && (strcmp(l->text + 3, " \1,[\2]") == 0
		|| strcmp(l->text + 3, ".B \1,[\2]") == 0);
}

/* Rn becomes Rn + n, 0 < |n| < 4096 */
bool armfn_steps(const struct line *l, long long *n)
{
	bool sub = armfn_is(l, "SUB", 2);

	if ((!sub && !armfn_is(l, "ADD", 2)) || l->reg[0] != l->reg[1] || l->reg[0] == SP
	    || !armfn_number(l, n) || *n <= 0 || *n >= 4096)
		return false;
	if (sub)
		*n = -*n;
	return true;
}

/* ADD Rn,Rn,#n : .. : L: LDR Rd,[Rn], with BAL L before the loop: the access
 * also goes to that place, and L behind it. Then it can step Rn. */
static void step_in_loop(void)
{
	char s[2 * MAXTEXT];
	long long n;
	int i, k, first;

	for (first = 0; first + 2 < armfn_nlines; first++) {
		if (!armfn_steps(&armfn_line[first], &n))
			continue;
		/* the step goes behind what does not use Rn */
		for (i = first; i + 2 < armfn_nlines && !armfn_ends_block(&armfn_line[i + 1])
		    && !((armfn_line[i + 1].defs | armfn_line[i + 1].uses) & BIT(armfn_line[first].reg[0])); i++)
			;
		if (i + 2 >= armfn_nlines || armfn_line[i + 1].kind != LABEL
		    || !plain_access(&armfn_line[i + 2]) || armfn_line[i + 2].reg[1] != armfn_line[first].reg[0]
		    || armfn_references(i + 1) != 1)
			continue;
		for (k = 0; armfn_line[k].kind != BRANCH || armfn_line[k].to != i + 1; k++)
			;
		if (armfn_line[k].conditional || armfn_line[k].table)
			continue;
		if (i > first) {
			armfn_print(&armfn_line[first], s);
			armfn_insert(i + 1, s);
			armfn_erase(first);
			if (k > first)
				k--;
			if (k > i)
				k++;
		}
		armfn_print(&armfn_line[i + 2], s);
		armfn_erase(i + 2);
		armfn_insert(i + 1, s);
		armfn_insert(k, s);
		armfn_analyze();
	}
}

void armfn_shorten(void)
{
	int i;
	long long n, m;
	char a[MAXTEXT], b[MAXTEXT], s[3 * MAXTEXT];

	for (i = 1; i < armfn_nlines; i++)
		if (armfn_is(&armfn_line[i], "CMP", 1) && armfn_number(&armfn_line[i], &n) && n == 0) {
			struct line *move = &armfn_line[i - 1];

			/* MOV Rd,Rs : CMP Rs,#0 */
			if (armfn_is(move, "MOV", 2) && strlen(move->text) == 7
			    && move->reg[1] == armfn_line[i].reg[0] && move->reg[0] < SP
			    && move->reg[1] < SP) {
				armfn_line[i].reg[0] = move->reg[0];
				armfn_masks(&armfn_line[i]);
				armfn_analyze();
			}
			if (flags_of_result(i)) {
				armfn_erase(i--);
				armfn_analyze();
			}
		}
	step_in_loop();
	/* a jump to a return */
	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == BRANCH && !armfn_line[i].conditional && !armfn_line[i].table
		    && armfn_line[i].to + 1 < armfn_nlines && armfn_line[armfn_line[i].to + 1].kind == RETURN) {
			armfn_print(&armfn_line[armfn_line[i].to + 1], s);
			if (strncmp(s, "LDMFD ", 6) == 0) {
				armfn_set(&armfn_line[i], s);
				armfn_analyze();
			}
		}
	for (i = 0; i + 1 < armfn_nlines; i++) {
		struct line *l = &armfn_line[i], *next = &armfn_line[i + 1];

		/* two words */
		if (armfn_symbol(l, a, &n) && armfn_symbol(next, b, &m) && strcmp(a, b) == 0
		    && (m - n == 4 || n - m == 4)
		    && (m > n) == (next->reg[0] > l->reg[0])) {
			int low = m > n ? l->reg[0] : next->reg[0];
			int high = m > n ? next->reg[0] : l->reg[0];

			if (n > m)
				n = m;
			sprintf(s, n != 0 ? "ADR R%d,%s%+lld" : "ADR R%d,%s", high, a, n);
			literal(l, s);
			sprintf(s, "LDMIA R%d,{R%d,R%d}", high, low, high);
			literal(next, s);
			i++;
			continue;
		}
		if (((armfn_word(l, LOAD, &n) && armfn_word(next, LOAD, &m)
			&& l->reg[0] != l->reg[1])
		     || (armfn_word(l, STORE, &n) && armfn_word(next, STORE, &m)))
		    && l->reg[1] == next->reg[1]
		    && ((n == 0 && m == 4 && l->reg[0] < next->reg[0])
			|| (n == 4 && m == 0 && l->reg[0] > next->reg[0]))) {
			int low = n == 0 ? l->reg[0] : next->reg[0];
			int high = n == 0 ? next->reg[0] : l->reg[0];

			sprintf(s, "%s R%d,{R%d,R%d}", l->kind == LOAD ? "LDMIA" : "STMIA",
			    l->reg[1], low, high);
			literal(l, s);
			armfn_erase(i + 1);
			continue;
		}
		/* drop words into registers that are free */
		if (drops(l, &n) && n > 0 && n <= 12
		    && (next->kind == POP || next->kind == RETURN)
		    && next->nregs > 1) {
			unsigned regs = 0;
			int lowest = next->reg[1], r;

			for (r = 2; r < next->nregs; r++)
				if (next->reg[r] < lowest)
					lowest = next->reg[r];
			for (r = lowest - 1; r >= 0 && n > 0; r--)
				if ((SCRATCH & BIT(r))
				    && !((next->live | next->uses | next->defs) & BIT(r))) {
					regs |= BIT(r);
					n -= 4;
				}
			if (n == 0) {
				armfn_print(next, b);
				strcpy(s, "LDMFD R12<,{");
				for (r = 0; r < lowest; r++)
					if (regs & BIT(r))
						sprintf(s + strlen(s), "R%d,", r);
				strcat(s, strchr(b, '{') + 1);
				literal(next, s);
				armfn_erase(i);
				continue;
			}
		}
		/* new arguments take the place of the old ones */
		if (drops(l, &n) && next->kind == PUSH && n == 4 * (next->nregs - 1)) {
			armfn_print(next, s);
			if (next->nregs == 2)
				sprintf(s, "STR R%d,[R12]", next->reg[1]);
			else {
				sprintf(b, "%s", strchr(s, '{'));
				sprintf(s, "STMIA R12,%s", b);
			}
			literal(l, s);
			armfn_erase(i + 1);
			continue;
		}
		/* store and step */
		if (((l->kind == STORE && l->nregs == 2) || (l->kind == LOAD && l->nregs == 2
			&& l->reg[0] != l->reg[1]))
		    && !l->conditional && l->reg[0] != l->reg[1]
		    && (strncmp(l->text + 3, " \1,[\2]", 7) == 0
			|| strncmp(l->text + 3, ".B \1,[\2]", 9) == 0)
		    && l->text[strlen(l->text) - 1] == ']'
		    && l->reg[1] != SP && (armfn_is(next, "ADD", 2) || armfn_is(next, "SUB", 2))
		    && next->reg[0] == l->reg[1] && next->reg[1] == l->reg[1]
		    && armfn_number(next, &n) && n > 0 && n < 4096) {
			armfn_print(l, b);
			sprintf(s, "%s,#%s%lld", b, next->text[0] == 'S' ? "-" : "", n);
			literal(l, s);
			armfn_erase(i + 1);
		}
	}
	/* step, then load or store */
	for (i = 0; i + 1 < armfn_nlines; i++)
		if (armfn_steps(&armfn_line[i], &n) && plain_access(&armfn_line[i + 1])
		    && armfn_line[i + 1].reg[1] == armfn_line[i].reg[0]) {
			armfn_print(&armfn_line[i + 1], b);
			sprintf(strchr(b, ']'), ",#%lld]<", n);
			literal(&armfn_line[i], b);
			armfn_erase(i + 1);
		}
}

/* Add the branches of the switches. */
bool armfn_switches(void)
{
	char s[MAXTEXT];
	int i, k, n = 0;

	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].table) {
			n++;
			for (k = 0; k < armfn_ncases; k++) {
				sprintf(s, "%s %s", k == armfn_ncases - 1 ? "BLAST" : "BTAB", armfn_cases[k]);
				armfn_insert(++i, s);
			}
		}
	return n == armfn_tables;
}

/* CMP Rn,#n with a number of its own, and the branch after it */
bool armfn_test_and_branch(int i, long long *n, char *condition)
{
	const struct line *b = &armfn_line[i + 1];

	if (i + 1 >= armfn_nlines || !armfn_is(&armfn_line[i], "CMP", 1) || armfn_line[i].conditional
	    || !armfn_number(&armfn_line[i], n) || *n < 0 || b->kind != BRANCH || !b->conditional
	    || b->table || b->text[0] != 'B' || strlen(b->text) < 4 || b->text[3] != ' ')
		return false;
	memcpy(condition, b->text + 1, 2);
	condition[2] = '\0';
	return true;
}

/* a <= x && x <= b is one comparison: (unsigned)(x - a) <= b - a */
void armfn_ranges(void)
{
	static const int scratch[] = { 8, 3, 2, 1, 0 };
	char low[3], high[3], s[2 * MAXTEXT];
	long long a, b, n;
	int i, k, r, t;

	for (i = 0; i + 4 < armfn_nlines; i++) {
		struct line *next = &armfn_line[i + 4];
		const char *condition;
		bool same;

		if (!armfn_test_and_branch(i, &a, low) || !armfn_test_and_branch(i + 2, &b, high)
		    || strcmp(low, "LT") != 0 || armfn_line[i].reg[0] != armfn_line[i + 2].reg[0]
		    || (armfn_line[i + 3].live & FLAGS) || a > 255 || b - a > 255 || b <= a)
			continue;
		same = strcmp(armfn_line[i + 1].target, armfn_line[i + 3].target) == 0;
		if (same && strcmp(high, "GT") == 0)
			condition = "HI";
		else if (same && strcmp(high, "GE") == 0)
			condition = "CS";
		else if (next->kind != LABEL || strcmp(next->target, armfn_line[i + 1].target) != 0)
			continue;
		else if (strcmp(high, "LE") == 0)
			condition = "LS";
		else if (strcmp(high, "LT") == 0)
			condition = "CC";
		else
			continue;
		r = t = armfn_line[i].reg[0];
		if (a != 0) {
			/* the difference may be needed anyway */
			t = -1;
			if (armfn_is(next, "SUB", 2) && next->reg[1] == r && next->reg[0] < SP
			    && armfn_number(next, &n) && n == a
			    && !(armfn_line[i + 3].live & BIT(next->reg[0]))) {
				t = next->reg[0];
				armfn_erase(i + 4);
			} else if (!(armfn_line[i + 3].live & BIT(r)))
				t = r;
			for (k = 0; t < 0 && k < 5; k++)
				if (!(armfn_line[i + 3].live & BIT(scratch[k])))
					t = scratch[k];
			if (t < 0)
				continue;
		}
		sprintf(s, "B%s %s", condition, armfn_line[i + 3].target);
		armfn_set(&armfn_line[i + 3], s);
		sprintf(s, "CMP R%d,#%lld", t, b - a);
		armfn_set(&armfn_line[i + 2], s);
		armfn_erase(i + 1);
		if (a != 0) {
			sprintf(s, "SUB R%d,R%d,#%lld", t, r, a);
			armfn_set(&armfn_line[i], s);
		} else
			armfn_erase(i);
		armfn_analyze();
	}
}

/* MOV Rd,#n where Rd is already n */
void armfn_repeated_numbers(void)
{
	bool known[SP];
	long long value[SP], n;
	int i, r;

	memset(known, 0, sizeof known);
	for (i = 0; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];

		if (l->kind == LABEL || l->kind == CALL || l->table) {
			memset(known, 0, sizeof known);
			continue;
		}
		if (armfn_loads_number(l, &n) && !l->conditional && !(l->defs & FLAGS)
		    && l->reg[0] < SP) {
			r = l->reg[0];
			if (known[r] && value[r] == n) {
				armfn_erase(i--);
				continue;
			}
			known[r] = true;
			value[r] = n;
			continue;
		}
		for (r = 0; r < SP; r++)
			if (l->defs & BIT(r))
				known[r] = false;
	}
	armfn_analyze();
}

/* An ordinary line that is the same in two places */
bool armfn_same_line(const struct line *a, const struct line *b)
{
	return a->kind != LABEL && a->kind != BRANCH && a->kind != RETURN
	    && a->kind == b->kind && a->nregs == b->nregs && !a->table && !b->table
	    && strcmp(a->text, b->text) == 0
	    && memcmp(a->reg, b->reg, a->nregs * sizeof a->reg[0]) == 0;
}

/* X ; BAL L ; ... ; X ; L: needs X only once. */
void armfn_share_tails(void)
{
	static int names;
	char s[2 * MAXTEXT], name[MAXTEXT];
	int i, n, t;

	for (i = 1; i < armfn_nlines; i++) {
		if (armfn_line[i].kind != BRANCH || armfn_line[i].conditional || armfn_line[i].table)
			continue;
		t = armfn_line[i].to;
		while (t > 0 && armfn_line[t - 1].kind == LABEL)
			t--;
		for (n = 0; i - n > 0 && t - n > 0; n++)
			if (!armfn_same_line(&armfn_line[i - n - 1], &armfn_line[t - n - 1]))
				break;
		if (n > 0 && strlen(armfn_line[i].target) < 30) {
			snprintf(name, sizeof name, "%.30sj%d", armfn_line[i].target, ++names);
			snprintf(s, sizeof s, "BAL %s", name);
			armfn_set(&armfn_line[i], s);
			snprintf(s, sizeof s, "%s:", name);
			armfn_insert(t - n, s);
			if (t - n <= i)
				i++;
			while (n-- > 0)
				armfn_erase(--i);
			armfn_analyze();
		}
		/* Bcc A ; BAL L ; A: */
		if (i > 0 && i + 1 < armfn_nlines && armfn_line[i - 1].kind == BRANCH
		    && armfn_line[i - 1].conditional && !armfn_line[i - 1].table
		    && armfn_line[i + 1].kind == LABEL
		    && strcmp(armfn_line[i + 1].target, armfn_line[i - 1].target) == 0) {
			memcpy(name, armfn_line[i - 1].text + 1, 2);
			name[2] = '\0';
			n = armfn_find(name, armfn_conditions);
			if (n < 0)
				continue;
			sprintf(s, "B%s %s", armfn_inverse[n], armfn_line[i].target);
			armfn_set(&armfn_line[i - 1], s);
			armfn_erase(i--);
			armfn_analyze();
		}
	}
	armfn_unused_labels();
}

/* The function is complete. */
