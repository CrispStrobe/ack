/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

#include <fcntl.h>
#include <limits.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "ack.h"
#include "list.h"
#include "grows.h"
#include "trans.h"
#include <local.h>
#include "data.h"
#include "version.h"
#include <signal.h>

#ifndef NORCSID
static char rcs_id[] = "$Id$";
static char rcs_ack[] = RCS_ACK;
#endif

static const char* language_suffix(const char* name)
{
	static const struct
	{
		const char* name;
		const char* suffix;
	} languages[] = {
		{ "c", ".c" },
		{ "pascal", ".p" },
		{ "pas", ".p" },
		{ "modula2", ".mod" },
		{ "modula-2", ".mod" },
		{ "m2", ".mod" },
		{ "basic", ".bas" },
		{ "fortran", ".f" },
		{ "fortran77", ".f" },
		{ "f77", ".f" },
		{ "occam", ".ocm" },
		{ "algol68", ".a68" },
		{ "a68", ".a68" },
		{ "em", ".e" },
		{ "assembler", ".s" },
		{ "asm", ".s" },
		{ NULL, NULL },
	};
	int i;

	if (*name == '.')
		name++;
	for (i = 0; languages[i].name; i++)
	{
		if (strcmp(languages[i].name, name) == 0)
			return languages[i].suffix;
	}
	return NULL;
}

static char* srcvar(void);
static char* getsuffix(void);
static char* orig_suffix; /* of the current source file */
static void varinit(void);
static void vieuwargs(int, char**);
static void firstarg(char*);
static int process(char*, const char*);
static int startrf(trf*);
static void block(trf*);
static int mayprep(void);
static void scanneeds(void);
static void setneeds(const char*, int);
static void noodstop(int);

int main(int argc, char** argv)
{
	list_elem* elem;
	char* frontend;
	int i;
	trf* phase;

	progname = (argc > 0 && argv[0]) ? argv[0] : "ack";
	varinit();
	vieuwargs(argc, argv);
	if ((frontend = getenv("ACKFE")))
	{
		setlist(frontend);
	}
	else
	{
		setlist(FRONTENDS);
	}
	if (callname)
	{
		if (!machine)
			machine = callname;
	}
	if (!machine && !(machine = getenv("ACKM")))
	{
#ifdef ACKM
		machine = ACKM; /* The default machine */
#else
		fuerror("No machine specified");
#endif
	}
	setlist(machine);
	/* Find the linker, needed for argument building */
	scanlist(l_first(tr_list), elem)
	{
		if (t_cont(*elem)->t_linker)
		{
			linker = t_cont(*elem);
		}
	}
	transini();
	scanneeds();
	if (n_error && !k_flag)
		exit(n_error);

	if (signal(SIGINT, noodstop) == SIG_IGN)
		signal(SIGINT, SIG_IGN);

	for (i = 0; i < input_count; i++)
	{
		if (!process(input_args[i].name, input_args[i].suffix) && !k_flag)
			exit(1);
	}
	orig.p_path = (char*)0;
	if (!rts)
		rts = ".";
	setsvar(keeps(RTS), keeps(rts));
	if (linker)
		getmapflags(linker);

	scanlist(l_first(tr_list), elem)
	{
		phase = t_cont(*elem);
		if (phase->t_combine && phase->t_do)
		{
			if (phase->t_blocked)
			{
#ifdef DEBUG
				if (debug)
				{
					vprint("phase %s is blocked\n", phase->t_name);
				}
#endif
				disc_inputs(phase);
				continue;
			}
			orig.p_keep = YES;
			orig.p_keeps = NO;
			orig.p_path = phase->t_origname;
			orig_suffix = orig.p_path ? strrchr(orig.p_path, SUFCHAR) : (char*)0;
			if (p_basename)
				throws(p_basename);
			if (orig.p_path)
			{
				p_basename = keeps(ack_basename(orig.p_path));
			}
			else
			{
				p_basename = 0;
			}
			if (!phase->t_next)
				phase->t_keep = YES;
			if (!startrf(phase) && !k_flag)
				exit(1);
		}
	}

	free(input_args);
	if (n_error)
		exit(n_error);

	exit(0);
}

static char* srcvar(void)
{
	return orig.p_path;
}

static char* getsuffix(void)
{
	/* -x can give a file the suffix of another language. */
	return orig_suffix;
}

/* The descriptor reader opens files with the literal em_dir. Its {EM}
 * variable also passes through mapflag, conditional and argument scans.
 * Quote only the path, leaving separators in the descriptor effective. */
static char* descriptor_path(const char* path)
{
	growstring result;

	gr_init(&result);
	for (; *path; path++)
	{
		if (strchr(" \t\\()*<>", *path))
			gr_add(&result, BSLASH);
		gr_add(&result, *path);
	}
	gr_add(&result, 0);
	return gr_final(&result);
}

static void varinit(void)
{
	/* initialize the string variables */
	char* envstr;
	extern char* em_dir;

	if ((envstr = getenv("ACKDIR")) != NULL)
	{
		em_dir = keeps(envstr);
#if defined(_WIN32) || defined(WIN32)
		/* Descriptor arguments interpret backslashes as escapes. */
		for (char* separator = em_dir; *separator; separator++)
			if (*separator == '\\')
				*separator = '/';
#endif
	}
	setsvar(keeps(HOME), descriptor_path(em_dir));
	setpvar(keeps(SRC), srcvar);
	setpvar(keeps(SUFFIX), getsuffix);
}

/************************* flag processing ***********************/

/* These flags historically read a decimal prefix. For -O the remainder
 * may also name optimizers, and the original text still supplies Optlist. */
static int option_number(const char* arg)
{
	int value = 0;

	if (!parse_int_prefix(arg + 2, &value))
		fuerror("-%c numeric value out of range", arg[1]);
	return value;
}

void vieuwargs(int argc, char** argv)
{
	char* argp;
	const char* forced_language = NULL;
	int nextarg;
	int eaten;
	int hide;

	firstarg(progname);
	input_args = getcore((size_t)(argc > 0 ? argc : 1) * sizeof(*input_args));

	nextarg = 1;

	while (nextarg < argc)
	{
		argp = argv[nextarg];
		nextarg++;
		if (strcmp(argp, "--version") == 0)
		{
			printf("ack (Amsterdam Compiler Kit, CrispStrobe fork) %s\n", ACK_VERSION);
			exit(0);
		}
		/* -x <language> forces the input language for following files;
		 * -x none returns to suffix-based detection.  A lone -x that is not
		 * followed by a known language stays a phase flag (em_m2 -x). */
		if (strcmp(argp, "-x") == 0 && nextarg < argc)
		{
			const char* suffix = language_suffix(argv[nextarg]);
			if (suffix != NULL)
			{
				forced_language = suffix;
				nextarg++;
				continue;
			}
			if (strcmp(argv[nextarg], "none") == 0)
			{
				forced_language = NULL;
				nextarg++;
				continue;
			}
		}
		else if (argp[0] == '-' && argp[1] == 'x' && argp[2] != '\0')
		{
			const char* suffix = language_suffix(&argp[2]);
			if (suffix != NULL)
			{
				forced_language = suffix;
				continue;
			}
			if (strcmp(&argp[2], "none") == 0)
			{
				forced_language = NULL;
				continue;
			}
		}
		if (argp[0] != '-' || argp[1] == 'l')
		{
			/* Not a flag, or a library */
			input_args[input_count].name = argp;
			input_args[input_count].suffix = forced_language;
			input_count++;
			continue;
		}

		/* Flags */
		hide = NO; /* Do not hide this flags to the phases */
		eaten = 0; /* Did not 'eat' tail of flag yet */
		switch (argp[1])
		{
			case 'm':
				if (machine)
					fuerror("Two machines?");
				machine = &argp[2];
				if (*machine == '\0')
				{
					fuerror("-m needs machine name");
				}
				eaten = 1;
				break;
			case 'o':
				if (nextarg >= argc)
				{
					fuerror("-o can't be the last flag");
				}
				if (outfile)
					fuerror("Two results?");
				outfile = argv[nextarg++];
				hide = YES;
				break;
			case 'O':
				Optlevel = option_number(argp);
				/* Bare -O and named optimizers default to level 1. */
				if (!Optlevel && argp[2] != '0')
					Optlevel = 1;
				Optlist = &argp[2];
				eaten = 1;
				break;
			case 'v':
			{
				int amount = argp[2] ? option_number(argp) : 1;

				if ((amount > 0 && v_flag > INT_MAX - amount)
				    || (amount < 0 && v_flag < INT_MIN - amount))
					fuerror("-v total out of range");
				v_flag += amount;
				eaten = argp[2] != '\0';
#ifdef DEBUG
				if (v_flag >= 3)
					debug = v_flag - 2;
#endif
				break;
			}
			case 'c':
				if (stopsuffix)
					fuerror("Two -c flags");
				stopsuffix = &argp[2];
				eaten = 1;
				if (*stopsuffix && *stopsuffix != SUFCHAR)
				{
					fuerror("-c flag has invalid tail");
				}
				break;
			case 'k':
				k_flag++;
				break;
			case 't':
				t_flag++;
				break;
			case 'R':
				eaten = 1;
				break;
			case 'r':
				if (argp[2] != SUFCHAR)
				{
					error("-r must be followed by %c", SUFCHAR);
				}
				l_add(&tail_list, &argp[2]);
				eaten = 1;
				break;
			case '.':
				if (rts)
				{
					if (strcmp(rts, &argp[1]) != 0)
						fuerror("Two run-time systems?");
				}
				else
				{
					rts = &argp[1];
					l_add(&head_list, rts);
					l_add(&tail_list, rts);
				}
				eaten = 1;
				break;
			case 0:
				nill_flag++;
				eaten++;
				hide = YES;
				break;
			case 'w':
				w_flag++;
				break;
			default: /* The flag is not recognized,
			   put it on the list for the sub-processes
			*/
#ifdef DEBUG
				if (debug)
				{
					vprint("Flag %s: phase dependent\n", argp);
				}
#endif
				l_add(&flags, keeps(argp));
				eaten = 1;
				hide = YES;
		}
		if (!hide)
		{
			char* tokeep;
			tokeep = keeps(argp);
			if (argp[1] == 'R')
			{
				l_add(&R_list, tokeep);
			}
			else
			{
				*tokeep |= NO_SCAN;
			}
			l_add(&flags, tokeep);
		}
		if (!eaten && argp[2])
		{
			werror("Unexpected characters at end of %s", argp);
		}
	}
	return;
}

static void firstarg(char* argp)
{
	char* name;

	name = strrchr(argp, '/');
	if (!name)
		name = strrchr(argp, '\\');
	if (name && *(name + 1))
	{
		name++;
	}
	else
	{
		name = argp;
	}
	callname = name;
}

/************************* argument processing ***********************/

static int process(char* arg, const char* forced_suffix)
{
	/* Process files & library arguments */
	trf* phase;
	trf* tmp;

#ifdef DEBUG
	if (debug)
		vprint("Processing %s\n", arg);
#endif
	p_suffix = forced_suffix ? forced_suffix : strrchr(arg, SUFCHAR);
	orig_suffix = (char*)p_suffix;
	orig.p_keep = YES; /* Don't throw away the original ! */
	orig.p_keeps = NO;
	orig.p_path = arg;
	if (arg[0] == '-' || !p_suffix)
	{
		if (linker)
			add_input(&orig, linker);
		return 1;
	}
	if (p_basename)
		throws(p_basename);
	p_basename = keeps(ack_basename(arg));
	/* Try to find a path through the transformations */
	switch (getpath(&phase))
	{
		case F_NOPATH:
			error("Cannot produce the desired file from %s", arg);
			if (linker)
				add_input(&orig, linker);
			return 1;
		case F_NOMATCH:
			if (stopsuffix)
				werror("Unknown suffix in %s", arg);
			if (linker)
				add_input(&orig, linker);
			return 1;
		case F_TRANSFORM:
			break;
	}
	if (!phase)
		return 1;
	for (tmp = phase; tmp; tmp = tmp->t_next)
		if (!tmp->t_visited)
		{
			/* The flags are set up once.
		   At the first time each phase is in a list.
		   The program name and flags may already be touched
		   by vieuwargs.
		*/
			tmp->t_visited = YES;
			if (tmp->t_priority < 0)
				werror("Using phase %s (negative priority)", tmp->t_name);
			if (!rts && tmp->t_rts)
				rts = tmp->t_rts;
			if (tmp->t_needed)
			{
				add_head(tmp->t_needed);
				add_tail(tmp->t_needed);
			}
		}
	if (phase->t_combine)
	{
		add_input(&orig, phase);
		return 1;
	}
	in = orig;
	return startrf(phase);
}

static int startrf(trf* first)
{
	/* Start the transformations at the indicated phase */
	trf* phase;

	phase = first;
	for (;;)
	{
		int do_preprocess = 0;
		int only_prep = 0;

		switch (phase->t_prep)
		{
			/* BEWARE, sign extension */
			case NO:
				break;
			default:
				if (!mayprep())
					break;
				/* fallthrough */
			case YES:
				do_preprocess = 1;
				break;
		}
		if (cpp_trafo && stopsuffix && strcmp(cpp_trafo->t_out, stopsuffix) == 0)
		{
			/* user explicitly asked for preprocessing */
			do_preprocess = 1;
			only_prep = 1;
		}

		if (do_preprocess)
		{
			if (!cpp_trafo)
				fuerror("No cpp present");
			if (!transform(cpp_trafo))
			{
				n_error++;
#ifdef DEBUG
				vprint("Pre-processor failed\n");
#endif
				return 0;
			}
		}
		if (only_prep)
		{
			break;
		}
		if (!transform(phase))
		{
			n_error++;
			block(phase->t_next);
#ifdef DEBUG
			if (debug)
			{
				if (!orig.p_path)
				{
					vprint("phase %s failed\n", phase->t_name);
				}
				else
				{
					vprint("phase %s for %s failed\n", phase->t_name, orig.p_path);
				}
			}
#endif
			return 0;
		}
		first = NO;
		phase = phase->t_next;
		if (!phase)
		{
#ifdef DEBUG
			if (debug)
				vprint(
				    "Transformation sequence complete for %s\n",
				    orig.p_path ? orig.p_path : "(combined)");
#endif
			/* No more work on this file */
			if (!in.p_keep)
			{
				fatal("attempt to discard the result file");
			}
			if (in.p_keeps)
				throws(in.p_path);
			in.p_keep = NO;
			in.p_keeps = NO;
			in.p_path = (char*)0;
			return 1;
		}
		if (phase->t_combine)
		{
			add_input(&in, phase);
			break;
		}
	}
	return 1;
}

static void block(trf* first)
{
	/* One of the input files of this phase could not be produced,
	   block all combiners taking their input from this one.
	*/
	trf* phase;
	for (phase = first; phase; phase = phase->t_next)
	{
		if (phase->t_combine)
			phase->t_blocked = YES;
	}
}

static int mayprep(void)
{
	int file;
	char fc;
	file = open(in.p_path, 0);
	if (file < 0)
		return 0;
	if (read(file, &fc, 1) != 1)
		fc = 0;
	close(file);
	return fc == '#';
}

static void scanneeds(void)
{
	list_elem* elem;
	scanlist(l_first(head_list), elem)
	{
		setneeds(l_content(*elem), 0);
	}
	l_clear(&head_list);
	scanlist(l_first(tail_list), elem)
	{
		setneeds(l_content(*elem), 1);
	}
	l_clear(&tail_list);
}

static void setneeds(const char* suffix, int tail)
{
	trf* phase;

	p_suffix = suffix;
	switch (getpath(&phase))
	{
		case F_TRANSFORM:
			for (; phase; phase = phase->t_next)
			{
				if (phase->t_needed)
				{
					if (tail)
						add_tail(phase->t_needed);
					else
						add_head(phase->t_needed);
				}
			}
			break;
		case F_NOMATCH:
			werror("\"%s\": unrecognized suffix", suffix);
			break;
		case F_NOPATH:
			werror("sorry, cannot produce the desired file(s) from %s files", suffix);
			break;
	}
}

static void noodstop(int sig)
{
	quit(-3);
}
