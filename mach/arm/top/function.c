/* Optimize a whole ARM function.
 *
 * The peephole optimizer gives its output to function_line(), which collects
 * the lines of a function. If every line is one that this file knows, the
 * function is improved with the registers' lifetimes:
 *
 * - what is the same each time is computed before a loop, not in it;
 * - copies between registers disappear, MUL and ADD become MLA;
 * - a division by a constant becomes a multiplication;
 * - instructions that a branch skips become conditional;
 * - the test of a loop goes to its end;
 * - small constants of two words come from the instructions, not from memory;
 * - a branch that depends on a known number goes straight to its target;
 * - a function gets no frame pointer if the stack pointer is known everywhere,
 *   and without calls it uses registers that need not be saved.
 *
 * A switch ends with a jump to an address from a table. The jump is kept with a
 * branch to each label of the tables after it, which is not written: all
 * conditional but the last. So these branches must stay as they are.
 *
 * All other functions are written as they came.
 *
 * R12 is the stack pointer and R13 the frame pointer. R0-R3, R8, R11 and R14
 * can change in a call. The assembler puts the address in R11 to store in a
 * variable, and constants that do not fit in an instruction, see uses_r11().
 */
#include <ctype.h>
#include "fn_internal.h"

struct line *armfn_line;
int armfn_nlines, armfn_size;
char (*armfn_cases)[16];
int armfn_ncases, armfn_casesize, armfn_tables;
bool armfn_three;

const char *const armfn_conditions[] = {
	"EQ", "NE", "CS", "CC", "HS", "LO", "MI", "PL", "VS", "VC", "HI", "LS",
	"GE", "LT", "GT", "LE", 0
};
const char *const armfn_inverse[] = {
	"NE", "EQ", "CC", "CS", "LO", "HS", "PL", "MI", "VC", "VS", "LS", "HI",
	"LT", "GE", "LE", "GT", 0
};

static char *raw;		/* the lines as they came */
static size_t rawlength, rawsize;
static char *aside;		/* constants between the lines */
static size_t asidelength, asidesize;
static bool collecting, unknown, constants;
bool armfn_marked;		/* uses a volatile variable */

static bool improve(void)
{
	struct frame f;
	char s[2 * MAXTEXT];
	int i;

	if (unknown || armfn_nlines == 0 || armfn_nlines > MAXLINES || !armfn_switches()
	    || (armfn_line[armfn_nlines - 1].kind != RETURN && (armfn_line[armfn_nlines - 1].kind != BRANCH
		|| armfn_line[armfn_nlines - 1].conditional))
	    || !armfn_analyze() || !armfn_prologue(&f))
		return false;
	/* only this puts a part of the result in R2 */
	armfn_three = false;
	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == POP && armfn_line[i].nregs == 4 && armfn_line[i].reg[3] == 2)
			armfn_three = true;
	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == RETURN) {
			armfn_line[i].uses = 0;
			armfn_masks(&armfn_line[i]);
		}
	if (!armfn_verify("initial", true))
		return false;
	armfn_arguments(&f);
	armfn_unused_labels();
	armfn_constant_loads();
	armfn_known_branches();
	armfn_push_and_pop();
	armfn_reuse_loads();
	while (armfn_remove_copies())
		;
	armfn_divisions();
	while (armfn_remove_copies())
		;
	armfn_small_numbers();
	armfn_zeros();
	while (armfn_remove_copies())
		;
	armfn_small_numbers();
	armfn_zeros();
	if (armfn_prologue(&f)) {
		armfn_park(&f);
		while (armfn_remove_copies())
			;
	}
	armfn_combine();
	armfn_narrow_stores();
	armfn_multiples();
	armfn_joins();
	while (armfn_remove_copies())
		;
	armfn_later_steps();
	armfn_rotate();
	armfn_unused_labels();
	armfn_known_tests();
	armfn_unused_labels();
	armfn_pack();
	armfn_negations();
	if (!armfn_analyze() || !armfn_verify("post-pack", true))
		return false;
	/* Offer all registers to the loops. small_frame() returns the others. */
	if (armfn_has_loop() && armfn_prologue(&f)) {
		if (armfn_balanced(&f))
			armfn_save_registers(&f, SAVED);
		armfn_loops(f.saved);
		armfn_loops(f.saved);
		armfn_narrow_stores();
	}
	armfn_ranges();
	while (armfn_remove_copies())
		;
	armfn_repeated_numbers();
	armfn_share_tails();
	armfn_conditional();
	armfn_unused_labels();
	armfn_only_counts();
	armfn_count_down();
	armfn_equal_parts();
	armfn_loaded_before_branch();
	armfn_same_tests();
	if (!armfn_analyze() || !armfn_verify("pre-frame", true))
		return false;
	if (armfn_prologue(&f)) {
		armfn_drop_later(&f);
		armfn_small_frame(&f);
	}
	armfn_analyze();
	armfn_lists();
	armfn_join_pushes();
	armfn_shorten();
	if (!armfn_analyze() || !armfn_verify("final", false))
		return false;
	armfn_args_begin(true);
	armfn_find_tails();
	for (i = 0; i < armfn_nlines; i++) {
		if (armfn_print_tail(i))
			continue;
		/* A call through a pointer. R15 is two instructions ahead: at the
		 * one after the jump. */
		if (i + 1 < armfn_nlines && armfn_line[i].kind == PUSH && armfn_line[i].nregs == 2
		    && armfn_line[i].reg[1] < SP && armfn_line[i + 1].kind == CALL
		    && strcmp(armfn_line[i + 1].target, ".cai") == 0) {
			printf("MOV R14,R15\nMOV R15,R%d\n", armfn_line[i].reg[1]);
			i++;
			continue;
		}
		if (armfn_line[i].kind == CALL && armfn_register_words(armfn_line[i].target) != 0)
			armfn_args_print(&armfn_line[i]);
		else if (!armfn_line[i].table || armfn_line[i].kind != BRANCH) {
			armfn_print(&armfn_line[i], s);
			puts(s);
		}
	}
	return true;
}

static void append(char **buffer, size_t *length, size_t *room, const char *s)
{
	size_t n = strlen(s);

	if (*length + n + 1 > *room) {
		*room = 2 * (*length + n + 1);
		*buffer = realloc(*buffer, *room);
		if (*buffer == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(*buffer + *length, s, n + 1);
	*length += n;
}

static void flush(void)
{
	if (collecting) {
		if (!improve()) {
			armfn_args_begin(false);
			fwrite(raw, 1, rawlength, stdout);
		}
		armfn_args_end();
	}
	if (asidelength != 0)
		fwrite(aside, 1, asidelength, stdout);
	rawlength = asidelength = 0;
	armfn_nlines = armfn_ncases = armfn_tables = 0;
	collecting = unknown = constants = armfn_marked = false;
}

void function_end(void)
{
	if (collecting)
		flush();
	armfn_args_other();	/* a label at the end of an assembly file */
}

/* The labels 1:, 2: .. can be defined again and again, and 1F and 1B are the
 * next and the last 1:. Give each its own name. */
static int labels, forward[10], back[10];

static bool numbered(const char *s)
{
	return *s == ' ' && isdigit((unsigned char) s[1]) && strcmp(s + 2, ":\n") == 0;
}

static bool name_labels(char *s)
{
	size_t n = strlen(s);
	int d;

	if (*s == ' ') {
		d = s[1] - '0';
		if (forward[d] == 0)
			forward[d] = ++labels;
		back[d] = forward[d];
		forward[d] = 0;
		sprintf(s, "Iq%d:", back[d]);
	} else if (*s == 'B' && n > 3 && s[n - 3] == ' '
	    && isdigit((unsigned char) s[n - 2])) {
		d = s[n - 2] - '0';
		if (s[n - 1] == 'F') {
			if (forward[d] == 0)
				forward[d] = ++labels;
			sprintf(s + n - 2, "Iq%d", forward[d]);
		} else if (s[n - 1] == 'B' && back[d] != 0)
			sprintf(s + n - 2, "Iq%d", back[d]);
		else
			return false;
	}
	return true;
}

/* A line of a table with the label s. False if it is something else. */
static bool table_label(const char *s, bool first)
{
	size_t n = strcspn(s, "\n");
	int i;

	if (*s != 'I' || n >= sizeof *armfn_cases || strspn(s, "I0123456789abcdef") != n)
		return false;
	if (first)
		armfn_tables++;
	for (i = 0; i < armfn_ncases; i++)
		if (strncmp(armfn_cases[i], s, n) == 0 && armfn_cases[i][n] == '\0')
			return true;
	if (armfn_ncases == armfn_casesize) {
		armfn_casesize = armfn_casesize ? 2 * armfn_casesize : 64;
		armfn_cases = realloc(armfn_cases, armfn_casesize * sizeof *armfn_cases);
		if (armfn_cases == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(armfn_cases[armfn_ncases], s, n);
	armfn_cases[armfn_ncases++][n] = '\0';
	return true;
}

/* A label that is not one of the code generator, I and a number */
static bool other_label(const char *s)
{
	size_t n = strcspn(s, " \t\n");

	return n > 1 && s[n - 1] == ':'
	    && (*s != 'I' || n == 2 || strspn(s + 1, "0123456789abcdef") != n - 2);
}

void function_line(const char *s)
{
	static bool first;	/* no label in this table yet */
	size_t n = strlen(s);
	char text[MAXTEXT + 16];

	armfn_find_constant(s);
	/* The constants that a function uses are written between its lines, in
	 * another section. They can as well come after it. */
	if (collecting && !constants && strncmp(s, ".sect ", 6) == 0
	    && strcmp(s, ".sect .text\n") != 0)
		constants = true;
	if (constants) {
		/* the address of a label: a branch can go there that is not seen */
		if (*s != '.')
			first = true;
		if (strncmp(s, ".data4\tI", 8) == 0 && table_label(s + 7, first))
			first = false;
		else if (strstr(s, "\tI") != 0 || strstr(s, " I") != 0 || strstr(s, ",I") != 0)
			unknown = true;
		append(&aside, &asidelength, &asidesize, s);
		if (strcmp(s, ".sect .text\n") == 0)
			constants = false;
		return;
	}
	/* A function starts with its frame and ends before a directive or the
	 * label of something else. That can start with a capital: a long name has
	 * no '_' in front. */
	if (collecting && (!isupper((unsigned char) *s) || other_label(s)) && !numbered(s))
		flush();
	if (!collecting) {
		if (strncmp(s, "STMFD R12<,{", 12) != 0 || strstr(s, "R13,R14}") == 0) {
			armfn_args_other();
			if (!armfn_args_label(s))
				fputs(s, stdout);
			return;
		}
		collecting = true;
		memset(forward, 0, sizeof forward);
		memset(back, 0, sizeof back);
	}
	/* the mark of the code generator has no other use */
	if (strcmp(s, "ORR R0,R0,#0\n") == 0) {
		armfn_marked = true;
		return;
	}
	append(&raw, &rawlength, &rawsize, s);
	if (unknown)
		return;
	if (n == 0 || n >= MAXTEXT || s[n - 1] != '\n' || armfn_nlines > MAXLINES) {
		unknown = true;
		return;
	}
	memcpy(text, s, n - 1);
	text[n - 1] = '\0';
	{
		struct line l;

		if (!name_labels(text) || !armfn_parse(text, &l))
			unknown = true;
		else
			armfn_insert(armfn_nlines, text);
	}
}
