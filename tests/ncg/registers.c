/* Two independent leaves and their pair. The pair overlaps both leaves,
 * but the leaves must not overlap each other. */
#include <stdio.h>
#define MAXMEMBERS 2
#define NREGS 4
static struct {
	int r_members[MAXMEMBERS];
	int mask;
	int r_iclash;
	struct { int t_token; } r_contents;
} machregs[NREGS] = {
	{{0, 0}, 0, 0, {0}},
	{{0, 0}, 10, 0, {0}},
	{{0, 0}, 12, 3, {0}},
	{{1, 2}, 14, 6, {0}}
};
typedef struct { short set_val[2]; } set_t, *set_p;
short clashlist[] = {1, 3, 0, 2, 3, 0, 1, 2, 3, 0};
#define clash(i, j) ((machregs[i].mask & (1 << (j))) != 0)
#include "../../mach/proto/ncg/verify.h"

int main(void)
{
	/* The killed token starts in the second word of the set. */
	set_t memory = {{0, 1}};
	machregs[1].r_contents.t_token = -1;
	machregs[2].r_contents.t_token = 11;
	machregs[3].r_contents.t_token = 12;
	if (stale_register(&memory) != 3) return 6;
	machregs[3].r_contents.t_token = 0;
	if (stale_register(&memory) != -1) return 7;
	machregs[0].r_contents.t_token = 12;
	if (stale_register(&memory) != 0) return 8;

	if (invalid_register()) return 1;
	machregs[1].mask ^= 8;
	if (!invalid_register()) return 2;
	machregs[1].mask ^= 8;
	clashlist[1] = 2;
	if (!invalid_register()) return 3;
	clashlist[1] = 3;
	machregs[3].r_members[1] = 3;
	if (!invalid_register()) return 4;
	machregs[3].r_members[1] = NREGS;
	if (!invalid_register()) return 5;
	puts("NCG register controls passed");
	return 0;
}
