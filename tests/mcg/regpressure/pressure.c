/* Register pressure regression for mcg on ARMv6-M (Cortex-M0).

 * The Thumb table has six allocatable integer registers (r0-r5); r6 is the
 * address scratch and r7 the frame pointer.  A loop join where one more value
 * is live than there are registers used to stop the code generator with
 * "vreg N still in stacked hreg ... at hop render": a value that had been
 * spilled inside the block was never reloaded before its use.
 *
 * Seven values are live across the join: a and i are loop-carried (phi
 * values), c, d, e and g are read inside the loop and live across it.
 */

int pressure(int n)
{
	int a = 1, c = 3, d = 4, e = 5, g = 6;
	int i = 0;

	while (i < n)
	{
		if ((i % 2) != 0) a = a + 1; else a = a - 1;
		i = i + c + d + e + g;
	}
	return a + c;
}
