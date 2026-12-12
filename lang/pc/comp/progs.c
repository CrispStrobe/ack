#include    "parameters.h"
#include	"debug.h"

#include	<stdlib.h>
#include	<string.h>
#include	<em.h>
#include	<assert.h>

#include	"progs.h"
#include	"LLlex.h"
#include	"def.h"
#include	"enter.h"
#include	"main.h"
#include	"scope.h"
#include	"type.h"

static int extflc;			/* number of external files */
static int inpflag = 0;			/* input mentioned in heading ? */
static int outpflag = 0;		/* output mentioned in heading ? */
static label extfl_label;		/* label of array of file pointers */

static void make_extfl_args(struct def *df);

void set_inp(void)
{
	inpflag = 1;
}

void set_outp(void)
{
	outpflag = 1;
}

void make_extfl(void)
{
	if( err_occurred ) return; 

	extfl_label = ++data_label;
	C_df_dlb(extfl_label);

	if( inpflag ) {
		const char *iname = (StdInputDef && StdInputDef->var_name)
			? StdInputDef->var_name : input;
		if (strncmp(iname, "_pstd", 5) == 0)
			C_exa_dnam((char *)iname);	/* shared with user units */
		else
			C_ina_dnam((char *)iname);
		C_con_dnam((char *)iname, (arith) 0);
	}
	else
		C_con_ucon("0", pointer_size);

	if( outpflag ) {
		const char *oname = (StdOutputDef && StdOutputDef->var_name)
			? StdOutputDef->var_name : output;
		if (strncmp(oname, "_pstd", 5) == 0)
			C_exa_dnam((char *)oname);	/* shared with user units */
		else
			C_ina_dnam((char *)oname);
		C_con_dnam((char *)oname, (arith) 0);
	}
	else
		C_con_ucon("0", pointer_size);

	extflc = 2;

	/* Process the identifiers in the global scope (at this point only
	 * the program parameters) in order of specification.
	 */
	make_extfl_args( GlobalScope->sc_def );
}

static void make_extfl_args(struct def *df)
{
	if( !df ) return;
	make_extfl_args(df->df_nextinscope);
	/* The runtime owns stderr even when named in the heading. It has
	 * no command-line file slot and must keep its external linkage. */
	if (df->df_flags & D_TCINIT)
		return;
	assert(df->df_flags & D_PROGPAR);
	if( df->var_name != input && df->var_name != output ) {
		C_ina_dnam(df->var_name);
		C_con_dnam(df->var_name, (arith) 0);
		extflc++;
	}
}

void call_ini(int nonlocal)
{
	if( options['T'] )	{
		/* -T (Turbo51's lean start): no trap handler, so no run-time
		 * error reports, and no arguments; the main program's LB
		 * where a procedure jumps to one of its labels (a try in the
		 * main program stores it itself: code.c), and the
		 * INPUT/OUTPUT table where the program uses them
		 * (std_files_setup) */
		if( !nonlocal )
			return;
		C_lxl((arith) 0);	/* LB, as _ini's mainlb */
		if( pointer_size == word_size )
			C_ste_dnam("_m_lb", (arith) 0);
		else
			C_sde_dnam("_m_lb", (arith) 0);
		return;
	}
	C_lxl((arith) 0);
	if( extflc )
		C_lae_dlb(extfl_label, (arith) 0);
	else
		C_zer(pointer_size);
	C_loc((arith) extflc);
	C_lxa((arith) 0);
	C_cal("_ini");
	C_asp(3 * pointer_size + word_size);
}

/* The INPUT and OUTPUT records are set up by _inistd (libpc/inistd.c).
 * Whether the program uses them is known only at the end of the main
 * body, so the main program branches from its start to a block at its
 * end (std_files_setup) that calls _inistd only when they were used, and
 * back: a program that uses neither links none of the set-up. */
static int std_files_used;
static label std_setup_label, std_body_label;

void use_std_file(struct def *df)
{
	if( df && (df == StdInputDef || df == StdOutputDef) )
		std_files_used = 1;
}

/* (after the main program: were INPUT or OUTPUT set up?) */
int std_files_were_used(void)
{
	return std_files_used && (inpflag || outpflag);
}

void use_std_files(void)
{
	std_files_used = 1;
}

void std_files_branch(void)
{
	std_setup_label = ++text_label;
	std_body_label = ++text_label;
	C_bra(std_setup_label);
	C_df_ilb(std_body_label);
}

void std_files_setup(void)
{
	/* the end of the main program: branch over the set-up block to the
	 * final _hlt (the global optimizer expects a procedure to end in a
	 * block that falls through, not in a branch) */
	label halt = ++text_label;

	C_bra(halt);
	C_df_ilb(std_setup_label);
	if( std_files_used && (inpflag || outpflag) )	{
		if( options['T'] )	{
			/* (what _ini would have stored: call_ini) */
			C_lae_dlb(extfl_label, (arith) 0);
			if( pointer_size == word_size )
				C_ste_dnam("_extfl", (arith) 0);
			else
				C_sde_dnam("_extfl", (arith) 0);
			C_loc((arith) extflc);
			C_ste_dnam("_extflc", (arith) 0);
		}
		C_cal("_inistd");
	}
	C_bra(std_body_label);
	C_df_ilb(halt);
}
