/* C A S E   S T A T E M E N T   C O D E   G E N E R A T I O N */
#include    "parameters.h"
#include	"debug.h"

#include	<alloc.h>
#include	<assert.h>
#include	<em.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"chk_expr.h"
#include	"main.h"
#include	"node.h"
#include	"type.h"
#include	"code.h"
#include	"error.h"
#include	"typequiv.h"
#include	"casestat.h"
#include	<em_abs.h>

/* On the 8051 targets (em_pc -Y) a case with at most CHAIN_MAX labels is
 * a chain of compares, as Turbo51 compiles it: no table, and no csa/csb
 * routine linked. */
#define CHAIN_MAX	6
extern arith sfr_base;

struct case_hdr	{
	struct case_hdr *ch_next;		/* in the free list */
	int ch_nrofentries;		/* number of case labels (intervals) */
	unsigned long ch_npoints;	/* number of selector values covered */
	int ch_ranges;			/* some label is a range lo..hi, lo<hi */
	struct type *ch_type;		/* type of case expression */
	arith ch_lowerbd;		/* lowest case label */
	arith ch_upperbd;		/* highest case label */
	struct case_entry *ch_entries;	/* the cases: sorted and disjoint */
};

/* ALLOCDEF "case_hdr" 5 */

struct case_entry	{
	struct case_entry *ce_next;	/* next in list */
	arith ce_low;			/* (lowest) value of case label */
	arith ce_high;			/* highest value; == ce_low unless the
					   label is a range lo..hi */
	label ce_label;			/* generated label */
};

/* ALLOCDEF "case_entry" 10 */

/* The constant DENSITY determines when CSA and when CSB instructions
   are generated. Reasonable values are: 2, 3, 4.
   On machines that have lots of address space and memory, higher values
   might also be reasonable. On these machines the density of jump tables
   may be lower.
*/
#define	compact(nr, low, up)	(nr != 0 && (up - low) / nr <= DENSITY)

/* Case label ranges lo..hi (a Turbo Pascal and ISO 10206 extension) are
   never blindly expanded: a CSA table that covers ranges must stay dense
   and have fewer than MAXCSA entries.  Otherwise, every range of more
   than RANGE_EXPAND values is tested with two comparisons, and only the
   remaining labels are dispatched through a CSA or CSB table.
*/
#define	MAXCSA		1024
#define	RANGE_EXPAND	8

#define	ce_size(ce)	((unsigned long) (ce)->ce_high \
				- (unsigned long) (ce)->ce_low + 1)

static void FreeCh(register struct case_hdr *);
static int AddCases(register struct case_hdr *, register struct node *, label);
static int AddOneCase(register struct case_hdr *, register struct node *, label);
static void CaseCode(label, struct case_hdr *, label, label);


void
CaseExpr(struct node *nd)
{
	/* Check the expression and generate code for it
	*/

	register struct node *expp = nd->nd_left;

	if( !ChkExpression(expp) ) return;
	MarkUsed(expp);

	if( !(expp->nd_type->tp_fund & T_ORDINAL) )	{
		node_error(expp, "case-expression must be ordinal");
		return;
	}

	if( !err_occurred )	{
		CodePExpr(expp);
		C_bra(nd->nd_lab);
	}
}

void
CaseEnd(
	struct node *nd,
	label exit_label,
	label default_label)
{
	/*	Stack a new case header and fill in the necessary fields.
		"default_label" labels the else/otherwise part; it is 0
		when there is none, and an unmatched selector then traps.
	*/
	register struct case_hdr *ch = new_case_hdr();
	register struct node *right;

	assert(nd->nd_class == Link && nd->nd_symb == CASE);

	ch->ch_type = nd->nd_left->nd_type;

	right = nd->nd_right;

	/* Now, create case label list
	*/
	while( right )	{
		assert(right->nd_class == Link && right->nd_symb == ':');

		if( !AddCases(ch, right->nd_left, right->nd_lab) )	{
				FreeCh(ch);
				return;
		}
		right = right->nd_right;
	}

	if( !err_occurred )
		CaseCode(nd->nd_lab, ch, exit_label, default_label);

	FreeCh(ch);
	FreeNode(nd);
}

static void FreeCh(register struct case_hdr *ch)
{
	/*	 free the allocated case structure	
	*/
	register struct case_entry *ce;

	ce = ch->ch_entries;
	while( ce )	{
		struct case_entry *tmp = ce->ce_next;

		free_case_entry(ce);
		ce = tmp;
	}

	free_case_hdr(ch);
}

static int AddCases(
	register struct case_hdr *ch,
	register struct node *nd,
	label CaseLabel)
{
	while( nd )	{
		if( !AddOneCase(ch, nd, CaseLabel) )
			return 0;
		nd = nd->nd_next;
	}
	return 1;
}

static int AddOneCase(
	register struct case_hdr *ch,
	register struct node *nd,
	label lbl)
{
	/*	"nd" is a case constant.  For a range lo..hi it holds lo,
		and nd->nd_right holds hi.
	*/
	register struct case_entry *ce;
	register struct case_entry *c1 = ch->ch_entries, *c2 = 0;
	struct node *hi = nd->nd_right;

	if( !TstCompat(ch->ch_type, nd->nd_type) ||
	    (hi && !TstCompat(ch->ch_type, hi->nd_type)) )	{
		node_error(nd, "case-statement: type incompatibility in case");
		return 0;
	}

	ce = new_case_entry();
	ce->ce_low = nd->nd_INT;
	ce->ce_high = hi ? hi->nd_INT : nd->nd_INT;
	ce->ce_label = lbl;
	if( ce->ce_low > ce->ce_high )	{
		node_error(nd, "case-statement: empty case label range");
		free_case_entry(ce);
		return 0;
	}
	if( bounded(ch->ch_type) )	{
		arith lo, up;

		getbounds(ch->ch_type, &lo, &up);
		if( ce->ce_low < lo || ce->ce_high > up )
			warning("case-statement: constant out of bounds");
	}

	/*	Keep the list sorted: skip all entries entirely below ce.
		The next entry must then lie entirely above it.
	*/
	while( c1 && c1->ce_high < ce->ce_low )	{
		c2 = c1;
		c1 = c1->ce_next;
	}
	if( c1 && c1->ce_low <= ce->ce_high )	{
		node_error(nd, "case-statement: multiple case entry");
		free_case_entry(ce);
		return 0;
	}
	ce->ce_next = c1;
	if( c2 )
		c2->ce_next = ce;
	else
		ch->ch_entries = ce;

	if( !ch->ch_nrofentries || ce->ce_low < ch->ch_lowerbd )
		ch->ch_lowerbd = ce->ce_low;
	if( !ch->ch_nrofentries || ce->ce_high > ch->ch_upperbd )
		ch->ch_upperbd = ce->ce_high;
	ch->ch_nrofentries++;
	ch->ch_npoints += ce_size(ce);
	if( ce->ce_high != ce->ce_low )
		ch->ch_ranges = 1;
	return 1;
}

static int UseCsa(unsigned long npoints, arith low, arith up, int ranges)
{
	unsigned long span = (unsigned long) up - (unsigned long) low;

	if( !compact(npoints, low, up) )
		return 0;
	/*	Without ranges every table entry stands for a label that was
		written in the source; keep the historic choice then.
	*/
	return !ranges || span < MAXCSA;
}

static void CaseCode(
	label lbl,
	struct case_hdr *ch,
	label exit_label,
	label default_label)
{
	label CaseDescrLab = ++data_label;	/* rom must have a label */

	register struct case_entry *ce;
	register arith val;
	/* expand_all: every label, including ranges, goes into one table */
	int expand_all = UseCsa(ch->ch_npoints, ch->ch_lowerbd,
				ch->ch_upperbd, ch->ch_ranges);
	unsigned long npoints = 0;	/* values in the table */
	int ntested = 0;		/* ranges tested explicitly */
	arith low = 0, up = 0;		/* bounds of the table */
	int use_csa;

	for( ce = ch->ch_entries; ce; ce = ce->ce_next )	{
		if( !expand_all && ce_size(ce) > RANGE_EXPAND )	{
			ntested++;
			continue;
		}
		if( !npoints )
			low = ce->ce_low;
		up = ce->ce_high;
		npoints += ce_size(ce);
	}
	use_csa = expand_all || UseCsa(npoints, low, up, ch->ch_ranges);

	if( sfr_base && ch->ch_nrofentries <= CHAIN_MAX )	{
		/* the selector is on the stack: for every label, pop it and go
		 * to the statement when it matches */
		C_df_ilb(lbl);
		for( ce = ch->ch_entries; ce; ce = ce->ce_next )	{
			label next = ++text_label;

			C_dup(word_size);
			if( ce->ce_low == ce->ce_high )	{
				C_loc(ce->ce_low);
				C_bne(next);
			}
			else	{
				label next2 = ++text_label;

				C_loc(ce->ce_low);
				C_blt(next2);
				C_dup(word_size);
				C_loc(ce->ce_high);
				C_ble(next2 + 1);
				C_df_ilb(next2);
				C_bra(next);
				C_df_ilb(++text_label);
			}
			C_asp(word_size);
			C_bra(ce->ce_label);
			C_df_ilb(next);
		}
		C_asp(word_size);
		if( default_label )
			C_bra(default_label);
		else if( options['T'] )
			/* -T: Turbo Pascal's case, where no label matching
			 * is no error (and no trap code is linked) */
			C_bra(exit_label);
		else	{
			C_loc((arith) ECASE);
			C_trp();
		}
		C_df_ilb(exit_label);
		return;
	}

	C_df_dlb(CaseDescrLab);
	if( default_label )
		C_rom_ilb(default_label);
	else if( options['T'] )
		C_rom_ilb(exit_label);	/* -T: no match is no error */
	else
		C_rom_icon("0", pointer_size);	/* no match: ECASE trap */

	if( use_csa ) {
		/* CSA */
		C_rom_cst(low);
		C_rom_cst(up - low);
		ce = ch->ch_entries;
		for( val = low; val <= up; val++ ) {
			while( ce && !expand_all && ce_size(ce) > RANGE_EXPAND )
				ce = ce->ce_next;
			assert(ce);
			if( val >= ce->ce_low )	{
				C_rom_ilb(ce->ce_label);
				if( val == ce->ce_high )
					ce = ce->ce_next;
			}
			else
				C_rom_icon("0", pointer_size);
		}
	}
	else	{
		/* CSB (possibly without entries) */
		C_rom_cst((arith) npoints);
		for( ce = ch->ch_entries; ce; ce = ce->ce_next )	{
			if( ce_size(ce) > RANGE_EXPAND )
				continue;
			for( val = ce->ce_low; ; val++ )	{
				C_rom_cst(val);
				C_rom_ilb(ce->ce_label);
				if( val == ce->ce_high )
					break;
			}
		}
	}

	C_df_ilb(lbl);
	if( ntested )	{
		/*	The selector is on the stack.  For every wide range:
			if lo <= selector && selector <= hi, pop it and go
			to the range's statement.
		*/
		for( ce = ch->ch_entries; ce; ce = ce->ce_next )	{
			label next;

			if( ce_size(ce) <= RANGE_EXPAND )
				continue;
			next = ++text_label;
			C_dup(word_size);
			C_loc(ce->ce_low);
			C_blt(next);
			C_dup(word_size);
			C_loc(ce->ce_high);
			C_bgt(next);
			C_asp(word_size);
			C_bra(ce->ce_label);
			C_df_ilb(next);
		}
	}
	C_lae_dlb(CaseDescrLab, (arith) 0);
	if( use_csa )
		C_csa(word_size);
	else
		C_csb(word_size);
 
	C_df_ilb(exit_label);
}
