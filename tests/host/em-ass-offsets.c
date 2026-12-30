/* Exercise offset boundaries without producing multi-gigabyte temporary files. */
#include <limits.h>
#include <string.h>
#include "../../util/ass/ass00.h"
#include "../../util/ass/assex.h"
#include "../../util/ass/assrl.h"

void pass_5(void);

#undef main
int main(int argc, char** argv)
{
	if (argc != 2)
		return 2;
	progname = argv[0];
	if (strcmp(argv[1], "text-size") == 0)
	{
		maxadr = LONG_MAX;
		textbytes = LONG_MAX - 1;
		prog_size = 2;
		pass_5();
	}
	else if (strcmp(argv[1], "text-offset") == 0)
	{
		tfile = tmpfil();
		textoff = LONG_MAX - 2;
		put16(0x1234);
		if (textoff != LONG_MAX)
			return 2;
		put8(0);
	}
	else if (strcmp(argv[1], "data-offset") == 0)
	{
		dfile = tmpfil();
		dataoff = LONG_MAX - 1;
		ext8(0);
		if (dataoff != LONG_MAX)
			return 2;
		ext8(0);
	}
	else if (strcmp(argv[1], "padding") == 0)
	{
		wordsize = ptrsize = 4;
		textbytes = LONG_MAX;
		eout = "overflow.out";
		copyout();
	}
	else if (strcmp(argv[1], "archive-eof") == 0)
	{
		ifile = tmpfil();
		xputc(42, ifile);
		rewind_tmpfil(ifile);
		libeof = LONG_MAX;
		inpoff = libeof - 2;
		if (xget8() != 42 || inpoff != libeof - 1)
			return 2;
		if (xget8() != EOF || inpoff != libeof - 1)
			return 2;
		return 0;
	}
	return 2;
}
