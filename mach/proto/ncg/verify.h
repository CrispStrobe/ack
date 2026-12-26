/* The allocator tests a bitmap, while erasereg walks a list. Reconstruct
 * overlaps independently from physical leaves so both views must agree. */
#if MAXMEMBERS != 0
static int register_leaves(int reg, unsigned char *state, unsigned char leaves[][NREGS])
{
	int i, j;
	if (state[reg])
		return state[reg] == 2;
	state[reg] = 1;
	if (!machregs[reg].r_members[0])
		leaves[reg][reg] = 1;
	for (i = 0; i < MAXMEMBERS; i++) {
		int child = machregs[reg].r_members[i];
		if (!child)
			continue;
		if (child < 0 || child >= NREGS || !machregs[reg].r_members[0]
		    || !register_leaves(child, state, leaves))
			return 0;
		for (j = 1; j < NREGS; j++)
			leaves[reg][j] |= leaves[child][j];
	}
	state[reg] = 2;
	return 1;
}

static int invalid_register(void)
{
	extern short clashlist[];
	unsigned char leaves[NREGS][NREGS] = {{0}};
	unsigned char state[NREGS] = {0};
	int i, j, k, pos = 0;

	for (i = 1; i < NREGS; i++)
		if (!register_leaves(i, state, leaves))
			return i;
	for (i = 1; i < NREGS; i++) {
		if (machregs[i].r_iclash != pos)
			return i;
		for (j = 1; j < NREGS; j++) {
			for (k = 1; k < NREGS; k++)
				if (leaves[i][k] && leaves[j][k])
					break;
			if (clash(i, j) != (k < NREGS))
				return i;
			if (k < NREGS && clashlist[pos++] != j)
				return i;
		}
		if (clashlist[pos++])
			return i;
	}
	return 0;
}
#endif

/* An unconditional kill (e.g. address/MEMORY for an indirect store)
 * must evict every cached token in the set, including condition codes.
 * Register frames have separate reference-count rules in match(). */
static int stale_register(set_p killed)
{
	int i;
	for (i = 0; i < NREGS; i++) {
		int token = machregs[i].r_contents.t_token;
		int bit = NREGS + token;
		if (token > 0 && (killed->set_val[bit / 16] & (1u << (bit % 16))))
			return i;
	}
	return -1;
}
