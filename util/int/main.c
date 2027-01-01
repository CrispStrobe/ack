/*
    Main loop
*/

/* $Id$ */

#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <setjmp.h>
#ifdef __EMSCRIPTEN__
#include <emscripten.h>

EM_JS(int, has_stdout_observer, (void), {
	return typeof Module['onStdoutPoll'] === 'function';
});
EM_JS(void, poll_stdout_observer, (void), {
	Module['onStdoutPoll']();
});
#endif

#include <em_abs.h>
#include "e.out.h"
#include "logging.h"
#include "nofloat.h"
#include "global.h"
#include "log.h"
#include "int_io.h"
#include "filequota.h"
#include "trap.h"
#include "warn.h"
#include "text.h"
#include "read.h"
#include "opcode.h"
#include "m_sigtrp.h"
#include "rsb.h"
#include "switch.h"
#include "whatever.h"
#include "host.h"
#include "linfil.h"
#include "wide.h"

char mess_file[64] = "int.mess"; /* name of message file */
long long em_fixed_clock_ms = -1;

#ifdef __EMSCRIPTEN__
EMSCRIPTEN_KEEPALIVE int em_fixed_clock_supported(void)
{
	return 1;
}
#endif

jmp_buf trapbuf;
char* prog_name;
int running; /* set if EM machine is running */

size maxstack; /* if set, max stack size */
size maxheap; /* if set, max heap size */

#ifdef LOGGING
extern long inr; /* from log.c */
#endif /* LOGGING */

static char* dflt_av[] = { "e.out", 0 }; /* default arguments */

/* Instruction budget (-n): 0 means unlimited. */
static unsigned long long insn_budget;

/* Source line stops (-E, -B, -S). A line event is one executed LIN or LNI;
 * an immediate repeat for the same line and file is not a new event.
 * The stop comes at the first event after line_skip that is a breakpoint
 * line or satisfies the step mode. Frames are compared by Local Base: the
 * EM stack grows down, so a deeper call has a smaller LB. */
#define MAX_BREAKPOINTS 64
#define MAX_BREAKPOINT_FILE 240
struct breakpoint
{
	long line;
	const char* file; /* optional, points into argv */
	size_t file_length;
};
static int line_stops;
static unsigned long long line_skip;
static unsigned long long line_events;
static struct breakpoint breakpoints[MAX_BREAKPOINTS];
static int nbreakpoints;
static int step_mode; /* 0 none, 'i' into, 'o' over, 'u' out */
static unsigned long step_frame;
static unsigned long local_distance;
static unsigned local_length;
struct frame_arguments_request line_arguments;
/* The previous instruction was a counted LIN/LNI for this line and file. */
static int previous_was_line;
static long previous_line;
static ptr previous_file;

static int line_stop_due(void)
{
	int i;
	unsigned long frame = (unsigned long)p2i(LB);

	if (line_events <= line_skip)
		return 0;
	for (i = 0; i < nbreakpoints; i++)
	{
		const struct breakpoint* point = &breakpoints[i];
		ptr fil = getFIL();

		if (point->line != getLIN())
			continue;
		/* FIL designates global data. Include the terminating NUL in the
		 * bounded comparison so a prefix cannot match a longer name. */
		if (!point->file || (fil != 0 && fil < HB && HB - fil > point->file_length
		        && memcmp(dt_fname(fil), point->file, point->file_length + 1) == 0))
			return 1;
	}
	switch (step_mode)
	{
		case 'i':
			return 1;
		case 'o':
			return frame >= step_frame;
		case 'u':
			return frame > step_frame;
	}
	return 0;
}

/* Parse a decimal count; returns 0 for an invalid value. Digits
 * are accumulated by hand: <em_abs.h> redefines ERANGE as an EM trap number. */
static int parse_decimal(const char* text, const char* end, unsigned long long* count)
{
	unsigned long long value = 0;

	if (text == end)
		return 0;
	for (; text != end; text++)
	{
		unsigned digit = (unsigned)(*text - '0');
		if (*text < '0' || *text > '9' || value > (ULLONG_MAX - digit) / 10)
			return 0;
		value = value * 10 + digit;
	}
	*count = value;
	return 1;
}

static int parse_count(const char* text, unsigned long long* count)
{
	return parse_decimal(text, text + strlen(text), count);
}

static int add_breakpoint(const char* text)
{
	const char* colon = strchr(text, ':');
	const char* file = colon ? colon + 1 : NULL;
	size_t length = 0;
	unsigned long long line;
	struct breakpoint* point;

	if (nbreakpoints == MAX_BREAKPOINTS
	    || !parse_decimal(text, colon ? colon : text + strlen(text), &line)
	    || line == 0 || line > 0x7fffffffUL)
		return 0;
	if (file)
	{
		for (; file[length]; length++)
			if (length == MAX_BREAKPOINT_FILE || (unsigned char)file[length] < 0x20
			    || (unsigned char)file[length] > 0x7e)
				return 0;
		if (length == 0)
			return 0;
	}
	point = &breakpoints[nbreakpoints++];
	point->line = (long)line;
	point->file = file;
	point->file_length = length;
	return 1;
}

static void bad_option(const char* option)
{
	fprintf(stderr, "%s: bad option: %s\n", prog_name, option);
	exit(1);
}

/** Check dynamically that the interpreter can run on the target machine. */
static void check_requirements(char* name)
{

	/* Verify that shift right supported signed shifts. According to ISO C90,
	 * this is not mandatory, we should not support it here!
	 */
	int shrv = -4;
	if ((shrv >> 1) != -2)
	{
		fprintf(
		    stderr, "%s compiled with compiler that does not support signed right shifts. Aborted.",
		    name);
		exit(1);
	}
}

int em_int_main(int argc, char* argv[])
{
	int i;
	volatile int nosetjmp = 1;
	int must_disassemble = 0;
	volatile int must_tally = 0;
	/* Preserve the count across longjmp from a guest trap handler. */
	static unsigned long long insn_count;
#ifdef EM_HAS_FILE_QUOTA
	int use_file_quota = 0;
#endif
#ifdef __EMSCRIPTEN__
	/* The poll supplies a flush opportunity even when the guest stops writing.
	 * Preserve the counter across longjmp from a guest trap. */
	static unsigned stdout_poll_count;
	const int observe_stdout = has_stdout_observer();
	stdout_poll_count = 0;
#endif

	prog_name = (argc > 0 && argv[0]) ? argv[0] : "em_int";
	em_fixed_clock_ms = -1;
	if (argc > 1 && strcmp(argv[1], "--wide-shared") == 0)
	{
		if (argc < 3 || argv[2][0] == '-')
			bad_option("--wide-shared (usage: em_int --wide-shared image.out [args...])");
		return em_int_wide_shared(argc - 2, argv + 2);
	}

	/* The bounded 4/8 runner has no legacy VM options or guest arguments. */
	if (argc > 1 && strcmp(argv[1], "--wide") == 0)
	{
		if (argc != 3 || argv[2][0] == '-')
			bad_option("--wide (usage: em_int --wide image.out)");
		return em_int_wide(argv[2]);
	}

	check_requirements(prog_name);

#ifndef __EMSCRIPTEN__
	if (argc == 2 && strcmp(argv[1], "--clock-capabilities") == 0)
	{
		printf("ack-em-fixed-clock 1 %llu\n", EM_FIXED_CLOCK_MAX_MS);
		return 0;
	}
#endif

#ifdef EM_HAS_FILE_QUOTA
	if (argc == 2 && strcmp(argv[1], "--file-limits") == 0)
	{
		em_file_quota_report();
		return 0;
	}
#endif

	/* Initialize the EM machine */
	PreIgnMask = 0;
	FRALimit = FRALIMIT;

	for (i = 1; i < argc; i++)
	{
#ifdef _WIN32
		if (strcmp(argv[i], "--stop-status") == 0)
		{
			em_tag_status = 1;
			continue;
		}
#endif
#ifdef EM_HAS_FILE_QUOTA
		if (strcmp(argv[i], "--file-limits") == 0)
		{
			use_file_quota = 1;
			continue;
		}
#endif
		if (*(argv[i]) == '-')
		{
			switch (*(argv[i] + 1))
			{
				case 'd': /* disassembly */
					must_disassemble = 1;
					break;
				case 'h': /* limit heap size */
				{
					unsigned long long limit;
					if (!parse_count(argv[i] + 2, &limit) || limit > (unsigned long long)LONG_MAX)
						bad_option(argv[i]);
					maxheap = (size)limit;
					break;
				}
				case 'I': /* IgnMask pre-setting */
				{
					unsigned long long bit;
					if (!parse_count(argv[i] + 2, &bit) || bit >= 16)
						bad_option(argv[i]);
					PreIgnMask = BIT((int)bit);
					break;
				}
				case 'n': /* instruction budget */
					if (!parse_count(argv[i] + 2, &insn_budget))
					{
						fprintf(stderr, "%s: bad instruction limit: %s\n", prog_name, argv[i]);
						exit(1);
					}
					break;
				case 'T': /* fixed UTC wall clock, milliseconds since the Unix epoch */
				{
					unsigned long long milliseconds;
					if (!parse_count(argv[i] + 2, &milliseconds) || milliseconds > EM_FIXED_CLOCK_MAX_MS)
						bad_option(argv[i]);
					em_fixed_clock_ms = (long long)milliseconds;
					break;
				}
				case 'E': /* line stops: skip this many line events */
					if (!parse_count(argv[i] + 2, &line_skip))
						bad_option(argv[i]);
					line_stops = 1;
					break;
				case 'B': /* line stops: breakpoint line or line:file */
					if (!add_breakpoint(argv[i] + 2))
						bad_option(argv[i]);
					line_stops = 1;
					break;
				case 'S': /* line stops: step i, o<LB> or u<LB> */
				{
					unsigned long long frame = 0;
					char mode = argv[i][2];

					if (mode == 'i' ? argv[i][3] != '\0'
					    : (mode != 'o' && mode != 'u') || !parse_count(argv[i] + 3, &frame)
					        || frame > 0xffffffffUL)
						bad_option(argv[i]);
					step_mode = mode;
					step_frame = (unsigned long)frame;
					line_stops = 1;
					break;
				}
				case 'V': /* line stops: local window at LB-distance, length bytes */
				{
					const char* text = argv[i] + 2;
					const char* colon = strchr(text, ':');
					unsigned long long distance = 0, length = 0;

					if (!colon || !parse_decimal(text, colon, &distance) ||
					    !parse_count(colon + 1, &length) || distance > 0xffffffffUL ||
					    length == 0 || length > FRAME_LOCALS_MAX_BYTES || length > distance ||
					    local_length != 0)
						bad_option(argv[i]);
					local_distance = (unsigned long)distance;
					local_length = (unsigned)length;
					break;
				}
				case 'A': /* line stops: argument offset:length:declared extent */
				{
					const char* text = argv[i] + 2;
					const char* colon = strchr(text, ':');
					const char* end = colon ? strchr(colon + 1, ':') : NULL;
					unsigned long long offset = 0, length = 0, extent = 0;
					if (!end || !parse_decimal(text, colon, &offset) ||
					    !parse_decimal(colon + 1, end, &length) || !parse_count(end + 1, &extent) ||
					    line_arguments.length || length == 0 || length > FRAME_LOCALS_MAX_BYTES ||
					    extent > 0xffffffffUL || length > extent || offset > extent - length)
						bad_option(argv[i]);
					line_arguments = (struct frame_arguments_request){(unsigned long)offset,
					    (unsigned)length, (unsigned long)extent};
					break;
				}
				case 'm': /* messagefile name override */
					snprintf(mess_file, sizeof(mess_file), "%s", argv[i] + 2);
					break;
				case 'r': /* FRALimit override */
				{
					unsigned long long limit;
					if (!parse_count(argv[i] + 2, &limit) || limit > (unsigned long long)INT_MAX)
						bad_option(argv[i]);
					FRALimit = (size)limit;
					break;
				}
				case 's': /* limit stack size */
				{
					unsigned long long limit;
					if (!parse_count(argv[i] + 2, &limit) || limit > (unsigned long long)LONG_MAX)
						bad_option(argv[i]);
					maxstack = (size)limit;
					break;
				}
				case 't': /* switch on tallying */
					must_tally = 1;
					break;
				case 'W': /* disable warning */
				{
					unsigned long long w;
					if (!parse_count(argv[i] + 2, &w) || w > (unsigned long long)INT_MAX)
						bad_option(argv[i]);
					set_wmask((int)w);
					break;
				}
				default:
					fprintf(stderr, "%s: bad option: %s\n", prog_name, argv[i]);
					exit(1);
			}
		}
#ifdef LOGGING
		else if (logarg(argv[i]))
		{
			/* interesting for the logging machine */
		}
#endif /* LOGGING */
		else
			break;
	}

	if (local_length && !step_mode && !nbreakpoints)
		bad_option("-V requires a breakpoint or step");
#ifndef LOGGING
	if (local_length)
		bad_option("-V requires shadow memory");
#endif

#ifdef LOGGING
	/* Initialize the logging machine */
	init_log();
#endif /* LOGGING */

#ifdef EM_HAS_FILE_QUOTA
	if (use_file_quota)
	{
		if (argc <= i || strcmp(mess_file, "int.mess") != 0 || must_tally)
			bad_option("--file-limits requires an image and the default diagnostics");
		em_file_quota_start(argv[i]);
	}
#endif
	if (argc > i)
		init(argc - i, argv + i);
	else
		init(1, dflt_av);

	/* Text dump only? */
	if (must_disassemble)
	{
		message("text segment disassembly produced; program was not run");
		disassemble();
		close_down(0);
	}

	/* Analyse FLAGS word */
	if (FLAGS & FB_TEST)
		must_test = 1;

	if (!em_file_quota_active() && (FLAGS & (FB_PROFILE | FB_FLOW | FB_COUNT)))
		must_tally = 1;

#ifdef NOFLOAT
	if (FLAGS & FB_REALS)
		warning(WFLUSED);
#endif /* NOFLOAT */

	if (FLAGS & FB_EXTRA)
		warning(WEXTRIGN);

	/* Call first procedure */
	running = 1; /* start the machine */
	OnTrap = TR_HALT; /* default trap handling */
	call(ENTRY, RSB_STP);

	/* Run the machine; at most insn_budget instructions when one is set. */
	insn_count = 0;
	while (running)
	{
#ifdef __EMSCRIPTEN__
		if (observe_stdout && ++stdout_poll_count == 4096)
		{
			stdout_poll_count = 0;
			poll_stdout_observer();
		}
#endif
		if (insn_budget)
		{
			if (insn_count == insn_budget)
			{
				running = 0;
				if (must_tally)
					out_tally();
				close_down_instruction_limit(insn_count, (unsigned long)p2i(PC));
			}
		}
		/* A handled trap can leave do_instr() through longjmp. */
		if (insn_budget || line_stops)
			insn_count++;
#ifdef LOGGING
		inr++;
		if (must_log && inr >= log_start)
		{
			/* log this instruction */
			logging = 1;
		}
#endif /* LOGGING */

		LOG(
		    ("@x9 PC = %lu OPCODE = %lu", PC,
		     btol(text_loc(PC)) < SECONDARY ? btol(text_loc(PC))
		                                    : btol(text_loc(PC)) + btol(text_loc(PC + 1))));

		newPC(PC); /* just check for validity */
		do_instr(nextPCbyte()); /* here it happens */

		if (line_stops)
		{
			if (!line_event)
				previous_was_line = 0;
			else if (previous_was_line && getLIN() == previous_line && getFIL() == previous_file)
				/* An unoptimized front end may emit the same LIN twice in a row
				 * (statement and expression). No code ran in between, so the
				 * repeat is not a new source line event. */
				line_event = 0;
			else
			{
				line_event = 0;
				previous_was_line = 1;
				previous_line = getLIN();
				previous_file = getFIL();
				line_events++;
				if (line_stop_due())
				{
					running = 0;
					if (must_tally)
						out_tally();
					close_down_line_stop(line_events, insn_count, getLIN(), dt_fname(getFIL()),
					    (unsigned long)p2i(LB), (unsigned long)p2i(PC), local_distance,
					    local_length);
				}
			}
		}

		if (must_tally)
		{
			tally();
		}

		if (signalled)
		{
			/* a signal has come in during this instruction */
			LOG(("@t1 signal %d caught by EM machine", signalled));
			trap_signal();
		}

		if (nosetjmp)
		{
			/* A trap enters a handler between source line events. */
			if (setjmp(trapbuf))
				previous_was_line = 0;
			nosetjmp = 0;
		}

#ifdef LOGGING
		log_eoi();
#endif /* LOGGING */
	}

	if (must_tally)
	{
		out_tally();
	}

	if (ES_def == DEFINED)
	{
		message("program exits with status %ld", ES);
		close_down((int)ES);
	}
	else
	{
		message("program exits with undefined status");
		close_down(0);
	}
	UNREACHABLE_CODE;
}
