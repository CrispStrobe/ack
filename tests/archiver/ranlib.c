/* Exercise the real rewrite with synthetic index counters and offsets.
 * No multi-gigabyte file or allocation is needed. */
#define main archiver_main
#include "../../util/arch/archiver.c"
#undef main

int main(int argc, char* argv[])
{
	struct ranlib entries[2] = { { .ran_off = 0, .ran_pos = 0 },
	                             { .ran_off = 2, .ran_pos = INT32_MAX - 59 } };
	char names[] = "a\0ab\0"; /* Five bytes and room for the internal pad. */

	if (argc != 4)
		return 2;
	tab = entries;
	tnum = tabsz = 2;
	tstrtab = names;
	tssiz = 5;
	strtabsz = sizeof(names);
	if (strcmp(argv[1], "first-high") == 0)
		tab[1].ran_pos += 2;
	else if (strcmp(argv[1], "host-limit") == 0)
		tab[1].ran_pos = LONG_MAX - 1;
	else if (strcmp(argv[1], "final-extent") == 0)
		offset = LONG_MAX - 59; /* The two raw members add 30 + 28 bytes. */
	else if (strcmp(argv[1], "many-symbols") == 0)
		tnum = INT32_MAX / SZ_RAN;
	else if (strcmp(argv[1], "many-strings") == 0)
		tssiz = INT32_MAX;
	else if (strcmp(argv[1], "last-even") != 0)
		return 2;

	/* Both real files are short raw members, so get() preserves the
	 * seeded index until it prepares the final output. */
	progname = argv[0];
	app_fl = true;
	temp_arch = "members.tmp";
	get(argc, argv);
	return 0;
}
