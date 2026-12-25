/* signal() and raise(): the handler gets the number, the variables of the
 * program survive, a handler can be interrupted itself, and longjmp() leaves
 * it. The exit status is the number of the check that failed. */

#include <setjmp.h>
#include <signal.h>
#include <unistd.h>

static volatile int first, second, order;
static jmp_buf out;

static void inner(int signum)
{
	char room[200];
	int i;

	for (i = 0; i < 200; i++)
		room[i] = i;
	second = signum;
	order = order * 10 + 2 + room[7] - 7;
}

static void outer(int signum)
{
	int a = 11, b = 22, c = 33;

	order = order * 10 + 1;
	raise(SIGUSR2);
	first = signum + a + b + c - 66;
	order = order * 10 + 3;
}

static void leave(int signum)
{
	longjmp(out, signum);
}

static int locals(int n)
{
	int i, sum = 0, table[50];
	register int kept = n * 3;

	for (i = 0; i < 50; i++)
		table[i] = i * n;
	signal(SIGUSR1, outer);
	signal(SIGUSR2, inner);
	if (raise(SIGUSR1) != 0)
		return -1;
	for (i = 0; i < 50; i++)
		sum += table[i];
	return sum + kept;
}

int main(void)
{
	int n;

	if (signal(SIGUSR1, outer) != SIG_DFL)
		return 1;
	if (signal(SIGUSR1, SIG_IGN) != outer)
		return 2;
	raise(SIGUSR1);
	if (first != 0)
		return 3;
	if (signal(SIGUSR1, inner) != SIG_IGN)
		return 4;
	if (locals(2) != 2456)
		return 5;
	if (first != SIGUSR1 || second != SIGUSR2)
		return 6;
	if (order != 123)
		return 7;
	if (signal(SIGUSR1, SIG_DFL) != SIG_DFL)	/* the signal reset it */
		return 8;
	for (n = 0; n < 3; n++) {
		signal(SIGTERM, leave);
		switch (setjmp(out)) {
		case 0:
			raise(SIGTERM);
			return 9;
		case SIGTERM:
			break;
		default:
			return 10;
		}
	}
	if (signal(SIGKILL, inner) != SIG_ERR)
		return 11;
	if (signal(1000, inner) != SIG_ERR)
		return 12;
	write(1, "signals ok\n", 11);
	return 0;
}
