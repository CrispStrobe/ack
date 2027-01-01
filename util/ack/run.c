/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "ack.h"
#include "list.h"
#include "trans.h"
#include "grows.h"
#include "data.h"
#include <signal.h>
#include "system.h"

#ifndef NORCSID
static char rcs_id[] = "$Id$";
#endif

#if !defined WIN32
#define O_BINARY 0
#endif

#define ARG_MORE 40 /* The size of args chunks to allocate */

static int run_exec(trf*);
static void x_arg(char*);

static char** arglist; /* The first argument */
static size_t argcount; /* The current number of arguments */
static size_t argmax; /* The maximum number of arguments so far */

int runphase(trf* phase)
{
	list_elem* elem;
	char* prog;
	int result;

	prog = phase->t_prog;
	if (v_flag || debug)
	{
		if (v_flag == 1 && !debug)
		{
			vprint("%s", phase->t_name);
			if (!phase->t_combine)
			{
				char* suffix = in.p_path ? strrchr(in.p_path, SUFCHAR) : (char*)0;

				vprint(" %s%s\n", p_basename ? p_basename : "", suffix ? suffix : "");
			}
			else
			{
				scanlist(l_first(phase->t_inputs), elem)
				{
					vprint(" %s", p_cont(*elem)->p_path);
				}
				vprint("\n");
			}
		}
		else
		{
			/* list all args */
			vprint("%s", prog);
			scanlist(l_first(phase->t_flags), elem)
			{
				vprint(" %s", l_content(*elem));
			}
			scanlist(l_first(phase->t_args), elem)
			{
				vprint(" %s", l_content(*elem));
			}
			vprint("\n");
		}
	}
	argcount = 0;
	x_arg(phase->t_name);
	scanlist(l_first(phase->t_flags), elem)
	{
		x_arg(l_content(*elem));
	}
	scanlist(l_first(phase->t_args), elem)
	{
		x_arg(l_content(*elem));
	}
	x_arg((char*)0);
	result = run_exec(phase);
	return result;
}

static int run_exec(trf* phase)
{
	int status;
	int oldstdin = -1;
	int oldstdout = -1;
	int ok = 1;

	fflush(stdout);
	fflush(stderr);

	if (phase->t_stdin)
	{
		int fd;

		if (!in.p_path)
			fatal("no input file for %s", phase->t_name);

		fd = open(in.p_path, O_RDONLY | O_BINARY);
		if (fd < 0)
		{
			error("cannot open %s", in.p_path);
			return 0;
		}
		oldstdin = dup(0);
		if (dup2(fd, 0) < 0)
		{
			close(fd);
			if (oldstdin != -1)
				close(oldstdin);
			error("cannot redirect stdin to %s", in.p_path);
			return 0;
		}
		if (fd != 0)
			close(fd);
	}

	if (phase->t_stdout)
	{
		int fd;

		if (!out.p_path)
		{
			if (oldstdin != -1)
			{
				dup2(oldstdin, 0);
				close(oldstdin);
			}
			fatal("no output file for %s", phase->t_name);
		}

		fd = open(out.p_path, O_CREAT | O_TRUNC | O_WRONLY | O_BINARY, 0666);
		if (fd < 0)
		{
			if (oldstdin != -1)
			{
				dup2(oldstdin, 0);
				close(oldstdin);
			}
			error("cannot create %s", out.p_path);
			return 0;
		}
		oldstdout = dup(1);
		if (dup2(fd, 1) < 0)
		{
			close(fd);
			if (oldstdout != -1)
				close(oldstdout);
			if (oldstdin != -1)
			{
				dup2(oldstdin, 0);
				close(oldstdin);
			}
			error("cannot redirect stdout to %s", out.p_path);
			return 0;
		}
		if (fd != 1)
			close(fd);
	}

	status = sys_system(phase->t_prog, (const char* const*)arglist);

	if (oldstdin != -1)
	{
		dup2(oldstdin, 0);
		close(oldstdin);
	}

	if (oldstdout != -1)
	{
		dup2(oldstdout, 1);
		close(oldstdout);
	}

	if (status)
	{
		if (status & 0177)
			error("%s died with signal %d", phase->t_prog, status & 0177);

		/* The assumption is that processes voluntarely
		   dying with a non-zero status already produced
		   some sort of error message to the outside world.
		*/
		n_error++;
		ok = 0;
	}
	return ok;
}

static void x_arg(char* string)
{
	/* Add one execute argument to the argument vector */
	if (argcount == argmax)
	{
		if (argmax == 0)
		{
			argmax = 2 * ARG_MORE;
			arglist = (char**)getcore(argmax * sizeof(char*));
		}
		else
		{
			if (argmax > SIZE_MAX / sizeof(char*) - ARG_MORE)
				fatal("too many arguments");
			argmax += ARG_MORE;
			arglist = (char**)changecore((char*)arglist, argmax * sizeof(char*));
		}
	}
	*(arglist + argcount++) = string;
}
