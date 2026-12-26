/* ARM instruction parsing, printing, IR edits, and liveness analysis. */
#include "fn_internal.h"

int armfn_find(const char *s, const char *const *list)
{
	int i;

	for (i = 0; list[i] != 0; i++)
		if (strcmp(s, list[i]) == 0)
			return i;
	return -1;
}

/* Text and registers */

void armfn_print(const struct line *l, char *out)
{
	const char *s;

	for (s = l->text; *s; s++)
		if (*s <= MAXREGS)
			out += sprintf(out, "R%d", l->reg[*s - 1]);
		else
			*out++ = *s;
	*out = '\0';
}

/* Does the assembler need R11 for this instruction? It takes another register,
 * and destroys it, if R11 is an operand: legal() does not allow that. */
static bool uses_r11(const struct line *l)
{
	const char *p;
	unsigned long n;
	int i;

	if (l->kind == STORE)
		return strchr(l->text, '[') == 0;
	if ((l->kind != ALU && l->kind != COMPARE)
	    || strncmp(l->text, "MOV", 3) == 0 || strncmp(l->text, "MVN", 3) == 0
	    || strncmp(l->text, "ADR ", 4) == 0)
		return false;
	p = strrchr(l->text, '#');
	if (p == 0 || (p > l->text + 4 && isupper((unsigned char) p[-1])))
		return false;	/* only registers, or LSL#n */
	if (!isdigit((unsigned char) p[1]) && p[1] != '-')
		return true;
	n = strtoll(p + 1, 0, 10) & 0xFFFFFFFFul;
	for (i = 0; i < 16; i++) {
		if (n <= 255)
			return false;
		n = (n << 2 | n >> 30) & 0xFFFFFFFFul;
	}
	return p[1] != '-' || strtoll(p + 1, 0, 10) < -255;
}

/* Routines of mach/arm/libem that take everything from the stack. The table
 * keeps nothing in a scratch register during a call of them. */
static bool stack_only(const char *name)
{
	static const char *const names[] = {
		".cai", ".los", ".sts", ".mli8", ".mlu8", ".dvi8", ".dvu8", ".rmi8", ".rmu8",
		".adf4", ".adf8", ".sbf4", ".sbf8", ".mlf4", ".mlf8", ".dvf4", ".dvf8",
		".cmf4", ".cmf8", ".fif4", ".fif8", ".fef4", ".fef8",
		".cff48", ".cff84", ".cif44", ".cif48", ".cif84", ".cif88",
		".cuf44", ".cuf48", ".cuf84", ".cuf88", ".cfi44", ".cfi48", ".cfi84",
		".cfi88", ".cfu44", ".cfu48", ".cfu84", ".cfu88", 0
	};

	return armfn_find(name, names) >= 0;
}

/* Compute the masks after a change of the registers. */
void armfn_masks(struct line *l)
{
	int i;

	l->defs &= FLAGS;
	l->uses &= FLAGS;
	for (i = 0; i < l->nregs; i++) {
		if (l->def[i])
			l->defs |= BIT(l->reg[i]);
		if (!l->def[i] || l->conditional)
			l->uses |= BIT(l->reg[i]);
	}
	/* a list: the stack pointer is changed and used */
	if (l->kind == PUSH || l->kind == POP) {
		l->defs |= BIT(SP);
		l->uses |= BIT(SP);
	}
	if (uses_r11(l))
		l->defs |= BIT(11);
	/* a base register that is stepped */
	if ((l->kind == LOAD || l->kind == STORE) && strstr(l->text, "],") != 0)
		l->defs |= BIT(l->reg[1]);
	/* A C function finds everything on the stack. Assembly routines may not. */
	if (l->kind == CALL) {
		l->uses |= BIT(SP) | BIT(FP);
		/* names of eight characters or more have no '_' in front */
		l->uses |= BIT(armfn_register_words(l->target)) - 1;
		if (l->target[0] != '.' || stack_only(l->target)
		    || armfn_register_words(l->target) != 0)
			l->defs |= SCRATCH | BIT(11) | BIT(LR);
		else if (strcmp(l->target, ".dvu") == 0 || strcmp(l->target, ".dvi") == 0)
			l->defs |= BIT(0) | BIT(1) | BIT(2) | BIT(3) | BIT(11) | BIT(LR);
		else
			l->uses |= SCRATCH | BIT(11);
	}
	if (l->kind == RETURN)
		l->uses |= BIT(0) | BIT(1) | BIT(SP) | (armfn_three ? BIT(2) : 0);
}

bool armfn_parse(const char *s, struct line *l)
{
	static const char *const alu[] = {
		"MOV", "MVN", "ADD", "SUB", "RSB", "AND", "ORR", "EOR", "BIC", "ADC",
		"SBC", "RSC", "MUL", "MLA", "UMULL", "SMULL", "UMLAL", "SMLAL",
		"ADR", 0
	};
	static const char *const compare[] = { "CMP", "CMN", "TEQ", "TST", 0 };
	static const char *const load[] = { "LDR", "LDRH", "LDRSB", "LDRSH", 0 };
	static const char *const store[] = { "STR", "STRH", 0 };
	char word[MAXTEXT], op[8], back[2 * MAXTEXT], *p, *out;
	const char *start = s, *t;
	size_t n = strlen(s);
	int k = 0;

	memset(l, 0, sizeof *l);
	l->to = -1;
	if (n == 0 || n >= MAXTEXT - 1)
		return false;
	for (t = s; *t; t++)
		if (!isprint((unsigned char) *t))
			return false;

	if (s[n - 1] == ':') {
		if (*s != 'I' || strchr(s, ' ') != 0)
			return false;
		l->kind = LABEL;
		strcpy(l->text, s);
		memcpy(l->target, s, n - 1);
		return true;
	}

	t = strchr(s, ' ');
	if (t == 0 || t == s)
		return false;
	memcpy(word, s, t - s);
	word[t - s] = '\0';

	/* the jump of a switch, and a branch to one of its labels */
	if (strncmp(s, "MOV R15,R", 9) == 0) {
		l->kind = COMPARE;
		l->table = true;
		l->nregs = 1;
		l->reg[0] = atoi(s + 9);
		strcpy(l->text, "MOV R15,\1");
		armfn_masks(l);
		armfn_print(l, back);
		return l->reg[0] < SP && strcmp(back, s) == 0;
	}
	if (strcmp(word, "BTAB") == 0 || strcmp(word, "BLAST") == 0) {
		l->kind = BRANCH;
		l->table = true;
		l->conditional = word[1] == 'T';
		strcpy(l->text, s);
		strcpy(l->target, t + 1);
		return true;
	}

	/* branches */
	if (strcmp(word, "BAL.L") == 0 || strcmp(word, "BAL") == 0
	    || (word[0] == 'B' && armfn_find(word + 1, armfn_conditions) >= 0)) {
		strcpy(l->text, s);
		strcpy(l->target, t + 1);
		if (strcmp(word, "BAL.L") == 0) {
			l->kind = CALL;
			l->defs = FLAGS;
		} else {
			if (t[1] != 'I')
				return false;
			l->kind = BRANCH;
			l->conditional = strcmp(word, "BAL") != 0;
			l->uses = l->conditional ? FLAGS : 0;
		}
		armfn_masks(l);
		return true;
	}

	/* the instruction, a condition, .S or .B */
	p = strchr(word, '.');
	if (p != 0)
		*p++ = '\0';
	if (strlen(word) >= sizeof op)
		return false;
	strcpy(op, word);
	if (p != 0) {
		if (strcmp(p, "S") == 0)
			l->defs |= FLAGS;
		else if (armfn_find(p, armfn_conditions) >= 0) {
			l->conditional = true;
			l->uses |= FLAGS;
		} else if (strcmp(p, "B") != 0
		    || (strcmp(op, "LDR") != 0 && strcmp(op, "STR") != 0))
			return false;
	}
	if (armfn_find(op, alu) >= 0)
		l->kind = ALU;
	else if (armfn_find(op, compare) >= 0) {
		l->kind = COMPARE;
		l->defs |= FLAGS;
	} else if (armfn_find(op, load) >= 0)
		l->kind = LOAD;
	else if (armfn_find(op, store) >= 0)
		l->kind = STORE;
	else if (strcmp(op, "STMFD") == 0)
		l->kind = PUSH;
	else if (strcmp(op, "LDMFD") == 0)
		l->kind = POP;
	else
		return false;
	if (strcmp(op, "ADC") == 0 || strcmp(op, "SBC") == 0 || strcmp(op, "RSC") == 0)
		l->uses |= FLAGS;

	/* the operands */
	out = l->text;
	memcpy(out, s, t - s);
	out += t - s;
	for (s = t; *s;) {
		if (*s == 'R' && isdigit((unsigned char) s[1])
		    && !isalnum((unsigned char) s[-1]) && s[-1] != '_' && s[-1] != '.') {
			int r = strtol(s + 1, &p, 10);

			if (r > 15 || k == MAXREGS || isalnum((unsigned char) *p) || *p == '_')
				return false;
			l->reg[k++] = r;
			*out++ = k;
			s = p;
		} else
			*out++ = *s++;
	}
	*out = '\0';
	l->nregs = k;
	/* the address of a label: a branch can go there that is not seen */
	if (strcmp(op, "ADR") == 0 && start[strcspn(start, ",") + 1] == 'I')
		return false;
	if (k == 0 || l->text[t - start + 1] != 1)
		return false;

	if (l->kind == PUSH || l->kind == POP) {
		if (l->reg[0] != SP || strncmp(t + 1, "R12<,{", 6) != 0 || k < 2
		    || l->conditional)
			return false;
		if (l->kind == POP) {
			for (k = 1; k < l->nregs; k++) {
				l->def[k] = true;
				if (l->reg[k] == PC)
					l->kind = RETURN;
				if (l->reg[k] == SP)
					return false;
			}
		}
	} else if (l->kind == ALU || l->kind == LOAD) {
		l->def[0] = true;
		if (strcmp(op, "UMULL") == 0 || strcmp(op, "SMULL") == 0) {
			if (l->nregs != 4)
				return false;
			l->def[1] = true;
		}
		/* The first two are used and changed. So they are in an instruction
		 * with a condition. */
		if (strcmp(op, "UMLAL") == 0 || strcmp(op, "SMLAL") == 0) {
			if (l->nregs != 4)
				return false;
			l->def[1] = true;
			l->conditional = true;
		}
		if (l->reg[0] == PC)
			return false;
	}
	/* [Rn]< and the program counter are not expected */
	if (l->kind != PUSH && l->kind != POP && l->kind != RETURN)
		for (k = 0; k < l->nregs; k++)
			if (l->reg[k] == PC)
				return false;
	if (l->kind != PUSH && l->kind != POP && l->kind != RETURN
	    && strchr(l->text, '<') != 0)
		return false;
	/* the stepped register is the second */
	if (strstr(l->text, "],") != 0 && (l->nregs != 2 || l->conditional))
		return false;
	armfn_masks(l);
	armfn_print(l, back);
	if (strcmp(back, start) != 0)
		return false;
	/* The processor does not know in which order a list is written. */
	if (l->kind == PUSH || l->kind == POP || l->kind == RETURN)
		for (k = 2; k < l->nregs; k++) {
			int j, r = l->reg[k];

			for (j = k; j > 1 && l->reg[j - 1] > r; j--)
				l->reg[j] = l->reg[j - 1];
			l->reg[j] = r;
		}
	return true;
}

void armfn_set(struct line *l, const char *s)
{
	if (!armfn_parse(s, l)) {
		fprintf(stderr, "arm function optimizer: bad line %s\n", s);
		exit(1);
	}
}

void armfn_insert(int at, const char *s)
{
	if (armfn_nlines == armfn_size) {
		armfn_size = armfn_size ? 2 * armfn_size : 256;
		armfn_line = realloc(armfn_line, armfn_size * sizeof *armfn_line);
		if (armfn_line == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memmove(armfn_line + at + 1, armfn_line + at, (armfn_nlines - at) * sizeof *armfn_line);
	armfn_nlines++;
	armfn_set(&armfn_line[at], s);
}

void armfn_erase(int at)
{
	memmove(armfn_line + at, armfn_line + at + 1, (armfn_nlines - at - 1) * sizeof *armfn_line);
	armfn_nlines--;
}

/* Is it this instruction, with this number of registers? */
bool armfn_is(const struct line *l, const char *op, int nregs)
{
	size_t n = strlen(op);

	return l->nregs == nregs && strncmp(l->text, op, n) == 0 && l->text[n] == ' ';
}

/* An ALU instruction whose last operand is #n */
bool armfn_number(const struct line *l, long long *n)
{
	const char *p = strrchr(l->text, '#');
	char *end;

	if (p == 0 || p[-1] != ',')
		return false;
	*n = strtoll(p + 1, &end, 10);
	return end != p + 1 && *end == '\0';
}

/* Rd, Rm, shifts and lists have limits in some instructions. */
bool armfn_legal(const struct line *l)
{
	int i;

	if (uses_r11(l))
		for (i = 0; i < l->nregs; i++)
			if (l->reg[i] == 11)
				return false;
	if (strncmp(l->text, "MUL ", 4) == 0 || strncmp(l->text, "MLA ", 4) == 0)
		return l->reg[0] != l->reg[1];
	if (strncmp(l->text + 1, "MULL ", 5) == 0 || strncmp(l->text + 1, "MLAL ", 5) == 0)
		return l->reg[0] != l->reg[1] && l->reg[0] != l->reg[3]
		    && l->reg[1] != l->reg[3];
	if ((l->kind == LOAD || l->kind == STORE) && strstr(l->text, "],") != 0)
		return l->reg[0] != l->reg[1];
	/* The lowest register is at the lowest address: another order would
	 * exchange the words. */
	if (l->kind == PUSH || l->kind == POP)
		for (i = 2; i < l->nregs; i++)
			if (l->reg[i - 1] >= l->reg[i])
				return false;
	return true;
}

/* Lifetimes */

/* Find the targets and the live registers. False if a target is missing. */
bool armfn_analyze(void)
{
	static int head[1024];
	static int *link, links;
	int i, k;
	bool changed;

	if (links < armfn_size) {
		links = armfn_size;
		link = realloc(link, links * sizeof *link);
		if (link == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	for (i = 0; i < 1024; i++)
		head[i] = -1;
#define HASH(s, h) { const char *q_; h = 0; for (q_ = s; *q_; q_++) h = h * 31 + (unsigned char) *q_; h %= 1024; }
	for (i = 0; i < armfn_nlines; i++) {
		unsigned h;

		armfn_line[i].live = 0;
		if (armfn_line[i].kind == LABEL) {
			HASH(armfn_line[i].target, h);
			link[i] = head[h];
			head[h] = i;
		}
	}
	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == BRANCH) {
			unsigned h;

			HASH(armfn_line[i].target, h);
			for (k = head[h]; k >= 0; k = link[k])
				if (strcmp(armfn_line[k].target, armfn_line[i].target) == 0)
					break;
			if (k < 0)
				return false;
			armfn_line[i].to = k;
		}
	do {
		unsigned next = 0;	/* live before the next line */

		changed = false;
		for (i = armfn_nlines - 1; i >= 0; i--) {
			struct line *l = &armfn_line[i];
			unsigned out = 0;

			if (l->kind == BRANCH) {
				struct line *t = &armfn_line[l->to];

				out = t->live;	/* a label uses nothing */
				if (l->conditional)
					out |= next;
			} else if (l->kind != RETURN)
				out = next;
			if (out != l->live) {
				l->live = out;
				changed = true;
			}
			next = l->uses | (out & ~(l->conditional ? 0 : l->defs));
		}
	} while (changed);
	return true;
}

bool armfn_ends_block(const struct line *l)
{
	return l->table || l->kind == BRANCH || l->kind == RETURN || l->kind == LABEL
	    || l->kind == CALL;
}
