/* Port 0 contract, startup data copy and BSS clearing. */
#include "bench.h"

static const unsigned char pattern[] = { 0x01, 0x02, 0x04, 0x08 };
int counter = 3;
unsigned char cleared[16];

int main(void)
{
	int i;
	unsigned char sum = 0;

	for (i = 0; i < 4; i++)
		OUT(pattern[i] | (counter << 4));
	counter++;
	OUT(counter);
	for (i = 0; i < 16; i++)
		sum |= cleared[i];
	OUT(sum);
	OUT(LATCH() ^ 0xff);
	OUT(IN());
	OUT(IN() + 1);
	return 0;
}
