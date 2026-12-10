/* D E S I G N A T O R   E V A L U A T I O N */

/*	Code generation for designators.
	This file contains some routines that generate code common to address
	as well as value computations, and leave a description in a "desig"
	structure. It also contains routines to load an address, load a value
	or perform a store.
*/

#include    "parameters.h"
#include	"debug.h"

#include	<stdlib.h>
#include	<assert.h>
#include	<em.h>

#include	"LLlex.h"
#include	"def.h"
#include	"lookup.h"
#include	"desig.h"
#include	"main.h"
/* next line DEBUG */
#include	"idf.h"
#include	"node.h"
#include	"scope.h"
#include	"type.h"
#include	"code.h"
#include	"tmpvar.h"
#include	"error.h"
#include	"progs.h"

struct desig	InitDesig = {DSG_INIT, 0, 0, NULL, 0};
struct withdesig *WithDesigs;



static int properly(struct desig *ds, arith size, int al)
{
	/*	Check if it is allowed to load or store the value indicated
		by "ds" with LOI/STI.
		- if the size is not either a multiple or a dividor of the
		  wordsize, then not.
		- if the alignment is at least "word" then OK.
		- if size is dividor of word_size and alignment >= size then OK.
		- otherwise check alignment of address. This can only be done
		  with DSG_FIXED.
	*/

	arith szmodword = size % word_size;	/* 0 if multiple of wordsize */
	arith wordmodsz = word_size % size;	/* 0 if dividor of wordsize */

	if( szmodword && wordmodsz ) return 0;
	if( al >= word_align ) return 1;
	if( szmodword && al >= szmodword ) return 1;

	return ds->dsg_kind == DSG_FIXED &&
	       ((! szmodword && ds->dsg_offset % word_align == 0) ||
		(! wordmodsz && ds->dsg_offset % size == 0));
}

void CodeCopy(struct desig *lhs, struct desig *rhs, arith sz, arith *psize)
{
	struct desig l, r;

	l = *lhs;
	r = *rhs;
	*psize -= sz;
	lhs->dsg_offset += sz;
	rhs->dsg_offset += sz;
	CodeAddress(&r);
	C_loi(sz);
	CodeAddress(&l);
	C_sti(sz);
}

void CodeMove(struct desig *rhs, struct node *left, struct type *rtp)
{
	struct desig dsl;
	struct desig *lhs = &dsl;
	struct type *ltp = left->nd_type;

	dsl = InitDesig;
	/*	Generate code for an assignment. Testing of type
		compatibility and the like is already done.
		Go through some (considerable) trouble to see if
		a BLM can be generated.
	*/

	if (IsConformantArray(rtp))
	{
		/* ISO 7185 6.6.3.7.1: assignment between conformant array
		 * parameters of the same schema uses dynamic size from the
		 * conformant array descriptor and EM bls.
		 */
		CodeAddress(rhs);
		CodeDesig(left, lhs);
		CodeAddress(lhs);
		if (rtp->arr_sclevel < proclevel)
		{
			C_lxa((arith)(proclevel - rtp->arr_sclevel));
			C_adp(rtp->arr_cfdescr + word_size);
			C_loi(word_size);
		}
		else
			C_lol(rtp->arr_cfdescr + word_size);
		C_inc();
		if (rtp->arr_sclevel < proclevel)
		{
			C_lxa((arith)(proclevel - rtp->arr_sclevel));
			C_adp(rtp->arr_cfdescr + 2 * word_size);
			C_loi(word_size);
		}
		else
			C_lol(rtp->arr_cfdescr + 2 * word_size);
		C_mli(word_size);
		C_loc(word_size - 1);
		C_adi(word_size);
		C_loc(word_size - 1);
		C_com(word_size);
		C_and(word_size);
		C_bls(word_size);
		return;
	}

	switch( rhs->dsg_kind )	{
	case DSG_LOADED:
		CodeDesig(left, lhs);
		if( rtp->tp_fund == T_STRINGCONST )	{
			arith sz = lhs->dsg_packed ? ltp->tp_psize : ltp->tp_size;
			CodeAddress(lhs);
			if( sz % word_size == 0 )	{
				C_blm(sz);
			}
			else	{
				/* EM blm requires a multiple of word_size; copy whole
				 * words with blm and any trailing bytes individually.
				 */
				arith words = (sz / word_size) * word_size;
				arith off;
				arith dst_tmp = NewPtr(0);
				arith src_tmp = NewPtr(0);

				if (pointer_size == word_size) {
					C_stl(dst_tmp);
					C_stl(src_tmp);
				} else {
					C_sdl(dst_tmp);
					C_sdl(src_tmp);
				}
				if (words > 0) {
					if (pointer_size == word_size) {
						C_lol(src_tmp);
						C_lol(dst_tmp);
					} else {
						C_ldl(src_tmp);
						C_ldl(dst_tmp);
					}
					C_blm(words);
				}
				for (off = words; off < sz; off++) {
					if (pointer_size == word_size)
						C_lol(src_tmp);
					else
						C_ldl(src_tmp);
					if (off)
						C_adp(off);
					C_loi((arith) 1);
					if (pointer_size == word_size)
						C_lol(dst_tmp);
					else
						C_ldl(dst_tmp);
					if (off)
						C_adp(off);
					C_sti((arith) 1);
				}
				FreePtr(src_tmp);
				FreePtr(dst_tmp);
			}
			return;
		}
		CodeStore(lhs, ltp);
		return;

	case DSG_PLOADED:
	case DSG_PFIXED:
		CodeAddress(rhs);
		CodeValue(rhs, rtp);
		CodeDStore(left);
		return;

	case DSG_FIXED:	{
		arith tpsize;

		CodeDesig(left, lhs);
		tpsize = lhs->dsg_packed ? ltp->tp_psize : ltp->tp_size;
		if( lhs->dsg_kind == DSG_FIXED &&
		    lhs->dsg_offset % word_size == rhs->dsg_offset % word_size &&
		    tpsize % word_size == 0
		  )	{
			arith size = tpsize;

			if( size > 6 * word_size )	{
				/*	Do a block move
				*/
				struct desig l, r;

				l = *lhs;
				r = *rhs;
				CodeAddress(&r);
				CodeAddress(&l);
				C_blm(size);
			}
			else	{
				arith sz;

				for( sz = 2 * word_size; sz; sz -= word_size) {
					while( size >= sz )
					/*	Then copy dwords, words.
						Depend on peephole optimizer
					*/
					CodeCopy(lhs, rhs, sz, &size);
				}
			}
			return;
		}
		if( tpsize > 0 )	{
			/* Fallback for unaligned / non-word-multiple memory copy
			 * (e.g., packed array of 10 chars into a packed record).
			 */
			arith dtmp = NewPtr(0);
			CodeAddress(lhs);
			if (pointer_size == word_size)
				C_stl(dtmp);
			else
				C_sdl(dtmp);
			C_loc(tpsize);
			if (pointer_size == word_size)
				C_lol(dtmp);
			else
				C_ldl(dtmp);
			CodeAddress(rhs);
			C_cal("_pmove");
			C_asp(2 * pointer_size + int_size);
			FreePtr(dtmp);
			return;
		}
		return;
	}
	default:
		crash("(CodeMove)");
		UNREACHABLE_CODE;
	}
}

void CodeValue(struct desig *ds, struct type *tp)
{
	/*	Generate code to load the value of the designator described
		in "ds"
	*/
	arith size = ds->dsg_packed ? tp->tp_psize : tp->tp_size;
	int algn = ds->dsg_packed ? tp->tp_palign : tp->tp_align;

	if( ds->dsg_fwd )	{
		C_cal(T51FwdName(ds->dsg_fwd, "get"));
		C_lfr(word_size);
		ds->dsg_fwd = 0;
		ds->dsg_kind = DSG_LOADED;
		return;
	}
	if( ds->dsg_bit && ds->dsg_kind == DSG_PLOADED )	{
		/* a bit: (byte and mask) <> 0; in a condition em_opt drops
		 * the tne and mach/i51 makes the test JB/JNB */
		C_loi((arith) 1);
		C_loc((arith) ds->dsg_bit);
		C_and(word_size);
		C_tne();
		ds->dsg_bit = 0;
		ds->dsg_kind = DSG_LOADED;
		return;
	}

	switch( ds->dsg_kind )	{
	case DSG_LOADED:
		return;

	case DSG_FIXED:
		if( ds->dsg_offset % word_size == 0 ) {
			if ( size == word_size ) {
				if( ds->dsg_name )
					C_loe_dnam(ds->dsg_name, ds->dsg_offset);
				else
					C_lol(ds->dsg_offset);
				break;
			} else if ( size == word_size * 2) {
				if( ds->dsg_name )
					C_lde_dnam(ds->dsg_name, ds->dsg_offset);
				else
					C_ldl(ds->dsg_offset);
				break;
			}
		}
		/* Fall through */
	case DSG_PLOADED:
	case DSG_PFIXED:
		if( properly(ds, size, algn) )	{
			CodeAddress(ds);
			C_loi(size);
			break;
		}
		if( size > 0 )	{
			/* Unaligned or non-word-multiple packed field: stage through
			 * a word-aligned local temporary via _pmove so EM loi is legal
			 * on strict-alignment and big-endian targets alike.
			 */
			arith load_sz = (size < word_size && word_size % size == 0)
				? size
				: ((size + word_size - 1) / word_size) * word_size;
			arith tmp_sz = (load_sz > word_size) ? load_sz : word_size;
			arith stmp = NewPtr(0);
			arith vtmp = TmpSpace(tmp_sz, word_align);

			CodeAddress(ds);
			if (pointer_size == word_size)
				C_stl(stmp);
			else
				C_sdl(stmp);
			if (load_sz > size) {
				C_zer(load_sz);
				C_lal(vtmp);
				C_sti(load_sz);
			}
			C_loc(size);
			C_lal(vtmp);
			if (pointer_size == word_size)
				C_lol(stmp);
			else
				C_ldl(stmp);
			C_cal("_pmove");
			C_asp(2 * pointer_size + int_size);
			FreePtr(stmp);
			C_lal(vtmp);
			C_loi(load_sz);
			break;
		}
		crash("(CodeValue)");
		break;

	case DSG_INDEXED:
		C_lar(word_size);
		break;

	default:
		crash("(CodeValue)");
		UNREACHABLE_CODE;
	}

	if (size < word_size && tp->tp_fund == T_SUBRANGE &&
	    BaseType(tp)->tp_fund == T_INTEGER && tp->sub_lb < 0) {
		C_loc(size);
		C_loc(word_size);
		C_cii();
	}
	ds->dsg_kind = DSG_LOADED;
}

/* Turbo51 bit: byte := byte or mask (how 1), and not mask (0), xor mask (2) */
void BitRMW(arith addr, arith mask, int how)
{
	if( pointer_size == word_size ) C_loc(addr); else C_ldc(addr);
	C_loi((arith) 1);
	C_loc(how == 0 ? (~mask & 0xFF) : mask);
	if( how == 1 ) C_ior(word_size);
	else if( how == 0 ) C_and(word_size);
	else C_xor(word_size);
	if( pointer_size == word_size ) C_loc(addr); else C_ldc(addr);
	C_sti((arith) 1);
}

void CodeStore(struct desig *ds, struct type *tp)
{
	/*	Generate code to store the value on the stack in the designator
		described in "ds"
	*/
	struct desig save;
	arith size = ds->dsg_packed ? tp->tp_psize : tp->tp_size;
	int algn = ds->dsg_packed ? tp->tp_palign : tp->tp_align;

	save = *ds;

	if( ds->dsg_fwd )	{
		C_cal(T51FwdName(ds->dsg_fwd, "put"));
		C_asp(word_size);
		ds->dsg_fwd = 0;
		ds->dsg_kind = DSG_INIT;
		return;
	}
	if( ds->dsg_bit && ds->dsg_kind == DSG_PLOADED )	{
		/* a bit: the value (0 or 1) is under the byte's address;
		 * set or clear the bit (SETB / CLR on an SFR) */
		label clr = ++text_label, done = ++text_label;

		C_asp(pointer_size);
		C_zeq(clr);
		BitRMW(ds->dsg_absaddr, (arith) ds->dsg_bit, 1);
		C_bra(done);
		C_df_ilb(clr);
		BitRMW(ds->dsg_absaddr, (arith) ds->dsg_bit, 0);
		C_df_ilb(done);
		ds->dsg_bit = 0;
		ds->dsg_kind = DSG_INIT;
		return;
	}
	
	switch( ds->dsg_kind )	{
	case DSG_FIXED:
		if( ds->dsg_offset % word_size == 0 ) {
			if ( size == word_size ) {
				if( ds->dsg_name )
					C_ste_dnam(ds->dsg_name, ds->dsg_offset);
				else
					C_stl(ds->dsg_offset);
				break;
			} else if ( size == word_size * 2) {
				if( ds->dsg_name )
					C_sde_dnam(ds->dsg_name, ds->dsg_offset);
				else
					C_sdl(ds->dsg_offset);
				break;
			}
		}
		/* Fall through */
	case DSG_PLOADED:
	case DSG_PFIXED:
		CodeAddress(&save);
		if( properly(ds, size, algn) )	{
			C_sti(size);
			break;
		}
		if( size > 0 )	{
			/* Unaligned or non-word-multiple packed field: pop address,
			 * spill the word-aligned stack value to a temporary, and copy
			 * the exact packed byte count via _pmove.
			 */
			arith store_sz = (size < word_size && word_size % size == 0)
				? size
				: ((size + word_size - 1) / word_size) * word_size;
			arith tmp_sz = (store_sz > word_size) ? store_sz : word_size;
			arith dtmp = NewPtr(0);
			arith vtmp = TmpSpace(tmp_sz, word_align);

			if (pointer_size == word_size)
				C_stl(dtmp);
			else
				C_sdl(dtmp);
			C_lal(vtmp);
			C_sti(store_sz);
			C_loc(size);
			if (pointer_size == word_size)
				C_lol(dtmp);
			else
				C_ldl(dtmp);
			C_lal(vtmp);
			C_cal("_pmove");
			C_asp(2 * pointer_size + int_size);
			FreePtr(dtmp);
			break;
		}
		crash("(CodeStore)");
		break;

	case DSG_INDEXED:
		C_sar(word_size);
		break;

	default:
		crash("(CodeStore)");
		UNREACHABLE_CODE;
	}

	ds->dsg_kind = DSG_INIT;
}

void CodeAddress(struct desig *ds)
{
	/*	Generate code to load the address of the designator described
	   	in "ds"
	*/

	if( ds->dsg_bit )
		error("a bit variable has no address");
	if( ds->dsg_fwd )	{
		error("an absolute Forward variable has no address here (it can be read and assigned)");
		ds->dsg_fwd = 0;
	}

	switch( ds->dsg_kind )	{
	case DSG_PLOADED:
		if( ds->dsg_offset )
			C_adp(ds->dsg_offset);
		break;

	case DSG_FIXED:
		if( ds->dsg_name )	{
			C_lae_dnam(ds->dsg_name, ds->dsg_offset);
			break;
		}
		C_lal(ds->dsg_offset);
		if( ds->dsg_def )
			ds->dsg_def->df_flags |= D_NOREG;
		break;
		
	case DSG_PFIXED:
		if ( word_size == pointer_size ) {
			if( ds->dsg_name )
				C_loe_dnam(ds->dsg_name, ds->dsg_offset);
			else
				C_lol(ds->dsg_offset);
			break;
		} else {
			if( ds->dsg_name )
				C_lde_dnam(ds->dsg_name, ds->dsg_offset);
			else
				C_ldl(ds->dsg_offset);
			break;
		}

	case DSG_INDEXED:
		C_aar(word_size);
		break;

	default:
		crash("(CodeAddress)");
		UNREACHABLE_CODE;
	}

	ds->dsg_offset = 0;
	ds->dsg_kind = DSG_PLOADED;
}

void CodeFieldDesig(struct def *df, struct desig *ds)
{
	/* Generate code for a field designator. Only the code common for
	   address as well as value computation is generated, and the
	   resulting information on where to find the designator is placed
	   in "ds". "df" indicates the definition of the field.
	*/

	if( ds->dsg_kind == DSG_INIT )	{
		/* In a WITH statement. We must find the designator in the
		   WITH statement, and act as if the field is a selection
		   of this designator.
		   So, first find the right WITH statement, which is the
		   first one of the proper record type, which is
		   recognized by its scope indication.
		*/
		struct withdesig *wds = WithDesigs;

		assert(wds != 0);

		while( wds->w_scope != df->df_scope )	{
			wds = wds->w_next;
			assert(wds != 0);
		}

		/* Found it. Now, act like it was a selection.
		*/
		if( !wds->w_node && wds->w_level != proclevel )	{
			/* self of a method, in a procedure nested in it:
			   self is a parameter of an enclosing procedure */
			C_lxa((arith) (proclevel - wds->w_level));
			C_adp(wds->w_desig.dsg_offset);
			C_loi(pointer_size);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_name = 0;
		}
		else	{
			*ds = wds->w_desig;
			assert(ds->dsg_kind == DSG_PFIXED);
		}
	}

	switch( ds->dsg_kind )	{
		case DSG_PLOADED:
		case DSG_FIXED:
			ds->dsg_offset += df->fld_off;
			break;

		case DSG_PFIXED:
		case DSG_INDEXED:
			CodeAddress(ds);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = df->fld_off;
			break;

		default:
			crash("(CodeFieldDesig)");
	}

	ds->dsg_packed = df->fld_flags & F_PACKED;
}

void CodeVarDesig(struct def *df, struct desig *ds)
{
	/*	Generate code for a variable represented by a "def" structure.
		Of course, there are numerous cases: the variable is local,
		it is a value parameter, it is a var parameter, it is one of
		those of an enclosing procedure, or it is global.
	*/
	struct scope *sc = df->df_scope;

	assert(ds->dsg_kind == DSG_INIT);

	if( df->var_abs == VA_FWD )	{
		/* Turbo51 "absolute Forward": the program says where; its
		 * get and put routines (lookup.c, T51EmitModuleEnd) */
		ds->dsg_kind = DSG_FIXED;
		ds->dsg_offset = 0;
		ds->dsg_name = 0;
		ds->dsg_fwd = df;
		return;
	}
	if( df->var_abs )	{
		/* Turbo51 "absolute <address>": the address is a constant, so
		 * on the i51 a byte in the SFR window becomes MOV direct. A
		 * byte-sized ordinal is accessed as one byte.
		 */
		if( pointer_size == word_size )
			C_loc(df->var_absaddr);
		else
			C_ldc(df->var_absaddr);
		ds->dsg_kind = DSG_PLOADED;
		ds->dsg_offset = 0;
		if( df->var_abs == VA_ABSBIT )	{
			ds->dsg_bit = 1 << df->var_bit;
			ds->dsg_absaddr = df->var_absaddr;
		}
		else if( (df->df_type->tp_fund & T_ORDINAL)
			 && df->df_type->tp_psize < df->df_type->tp_size )
			ds->dsg_packed = 1;
		return;
	}

	if( df->var_name )	{
		/* this variable has been given a name, so it is global.
		   It is directly accessible.
		*/
		use_std_file(df);
		ds->dsg_name = df->var_name;
		ds->dsg_offset = 0;
		ds->dsg_kind = DSG_FIXED;
		if( df->var_byte )
			ds->dsg_packed = 1;	/* Turbo51: one byte (lookup.c) */
		return;
	}

	if( sc->sc_level != proclevel )	{
		/* the variable is local to a statically enclosing procedure.
		*/
		assert(proclevel > sc->sc_level);

		df->df_flags |= D_NOREG;
		if( df->df_flags & (D_VARPAR|D_VALPAR) )	{
			/* value or var parameter
			*/
			C_lxa((arith) (proclevel - sc->sc_level));
			if( (df->df_flags & D_VARPAR) ||
			    IsConformantArray(df->df_type) )	{
				/* var parameter or conformant array.
				   For conformant array's, the address is
				   passed.
				*/
				C_adp(df->var_off);
				C_loi(pointer_size);
				ds->dsg_offset = 0;
				ds->dsg_kind = DSG_PLOADED;
				if( (df->df_flags & D_VARPAR) && T51Bytes()
				    && df->df_type->tp_psize != df->df_type->tp_size )
					ds->dsg_packed = 1;	/* lookup.c */
				return;
			}
		}
		else
			C_lxl((arith) (proclevel - sc->sc_level));

		ds->dsg_kind = DSG_PLOADED;
		ds->dsg_offset = df->var_off;
		return;
	}

	/* Now, finally, we have a local variable or a local parameter
	*/
	if( (df->df_flags & D_VARPAR) || IsConformantArray(df->df_type) )
		/* a var parameter; address directly accessible. */
		ds->dsg_kind = DSG_PFIXED;
	else
		ds->dsg_kind = DSG_FIXED;

	ds->dsg_offset = df->var_off;
	ds->dsg_def = df;
	/* Turbo51: what a var parameter reaches may be stored packed
	 * (lookup.c, T51Bytes) */
	if( (df->df_flags & D_VARPAR) && T51Bytes()
	    && df->df_type->tp_psize != df->df_type->tp_size )
		ds->dsg_packed = 1;
}

void CodeBoundDesig(struct def *df, struct desig *ds)
{
	/* Generate code for the lower- and upperbound of a conformant array */

	assert(ds->dsg_kind == DSG_INIT);

	if( df->df_scope->sc_level < proclevel )	{
		C_lxa((arith) (proclevel - df->df_scope->sc_level));
		C_lof(df->bnd_type->arr_cfdescr);
		if( df->df_kind == D_UBOUND )	{
			C_lxa((arith) (proclevel - df->df_scope->sc_level));
			C_lof(df->bnd_type->arr_cfdescr+word_size);
			C_adi(word_size);
		}
	}
	else	{
		C_lol(df->bnd_type->arr_cfdescr);
		if( df->df_kind == D_UBOUND )	{
			C_lol(df->bnd_type->arr_cfdescr+word_size);
			C_adi(word_size);
		}
	}

	ds->dsg_kind = DSG_LOADED;
}

void CodeFuncDesig(struct def *df, struct desig *ds)
{
	/* generate code to store the function result */

	if( df->df_scope->sc_level + 1 < proclevel )	{
		/* Assignment to function-identifier in the declaration-part of
		   the function (i.e. in the statement-part of a nested function
		   or procedure).
		*/
		if( !options['R'] ) {
			C_loc((arith)1);
			C_lxl((arith) (proclevel - df->df_scope->sc_level - 1));
			C_adp(df->prc_bool);
			C_sti(int_size);
		}

		C_lxl((arith) (proclevel - df->df_scope->sc_level - 1));
		ds->dsg_kind = DSG_PLOADED;
	}
	else	{
		/* Assignment to function-identifier in the statement-part of
		   the function.
		*/
		if( !options['R'] ) {
			C_loc((arith)1);
			C_stl(df->prc_bool);
		}

		ds->dsg_kind = DSG_FIXED;
	}
	assert(df->prc_res < 0);
	ds->dsg_offset = df->prc_res;
}

void CodeDesig(struct node *nd, struct desig *ds)
{
	/*	Generate code for a designator. Use divide and conquer
		principle
	*/
	struct def *df;

	switch( nd->nd_class )	{	/* Divide */
	case Def:
		df = nd->nd_def;

		switch( (int) df->df_kind )	{
		case D_FIELD:
			CodeFieldDesig(df, ds);
			break;

		case D_VARIABLE:
			if ((df->df_flags & D_RESULT) && df->var_result
			    && df->var_result->prc_res && !options['R'])
			{
				/* Turbo Pascal's "result": the function result
				 * flag is set by an assignment to it, as
				 * CodeFuncDesig does for the function name */
				if (df->var_result->df_scope->sc_level + 1 < proclevel)
				{
					C_loc((arith) 1);
					C_lxl((arith) (proclevel
						- df->var_result->df_scope->sc_level - 1));
					C_adp(df->var_result->prc_bool);
					C_sti(int_size);
				}
				else
				{
					C_loc((arith) 1);
					C_stl(df->var_result->prc_bool);
				}
			}
			CodeVarDesig(df, ds);
			break;

		case D_LBOUND:
		case D_UBOUND:
			CodeBoundDesig(df, ds);
			break;

		case D_FUNCTION:
			CodeFuncDesig(df, ds);
			break;

		default:
			crash("(CodeDesig) Def");
		}
		break;

	case LinkDef:
		assert(nd->nd_symb == '.');

		if (nd->nd_left->nd_class == Call)
		{
			/* Constructed (record) return value: CodePExpr pushes pointer to
			 * caller-allocated temporary holding the returned record.
			 */
			CodePExpr(nd->nd_left);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_packed = 0;
		}
		else
			CodeDesig(nd->nd_left, ds);
		CodeFieldDesig(nd->nd_def, ds);
		break;

	case Arrsel:	{
		struct type *tp;

		assert(nd->nd_symb == '[' || nd->nd_symb == UPTO);

		tp = nd->nd_left->nd_type;
		if (tp->tp_fund == T_STRINGCONST)
		{
			/* Indexing a string constant: cBASEDIGITS[i] (1-based) */
			struct type *idxtp = nd->nd_right->nd_type;
			C_lae_dlb(nd->nd_left->nd_SLA, (arith) 0);
			CodePExpr(nd->nd_right);
			C_dec();
			if (idxtp->tp_size != pointer_size)
			{
				C_loc(idxtp->tp_size);
				C_loc(pointer_size);
				C_cii();
			}
			C_ads(pointer_size);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_packed = 1;
			break;
		}
		if (IsDynArray(tp))
		{
			struct type *idxtp = nd->nd_right->nd_type;

			if (nd->nd_left->nd_class == Call)
				CodePExpr(nd->nd_left);
			else
			{
				CodeDesig(nd->nd_left, ds);
				CodeValue(ds, tp);
			}
			CodePExpr(nd->nd_right);
			if (idxtp->tp_size != pointer_size)
			{
				C_loc(idxtp->tp_size);
				C_loc(pointer_size);
				C_cii();
			}
			if (tp->arr_elsize != 1)
			{
				C_loc(tp->arr_elsize);
				if (word_size != pointer_size)
				{
					C_loc(word_size);
					C_loc(pointer_size);
					C_cii();
				}
				C_mli(pointer_size);
			}
			C_ads(pointer_size);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_packed = 0;
			break;
		}
		if (tp->tp_fund == T_POINTER)
		{
			struct type *etp = PointedtoType(tp);
			struct type *idxtp = nd->nd_right->nd_type;
			arith elsz = (etp == char_type) ? (arith) 1
				: ((etp && etp != error_type && etp->tp_size > 0)
					? align(etp->tp_size, etp->tp_align) : (arith) 1);

			if (nd->nd_left->nd_class == Call)
				CodePExpr(nd->nd_left);
			else
			{
				CodeDesig(nd->nd_left, ds);
				CodeValue(ds, tp);
			}
			CodePExpr(nd->nd_right);
			if (idxtp->tp_size != pointer_size)
			{
				C_loc(idxtp->tp_size);
				C_loc(pointer_size);
				C_cii();
			}
			if (elsz != 1)
			{
				C_loc(elsz);
				if (word_size != pointer_size)
				{
					C_loc(word_size);
					C_loc(pointer_size);
					C_cii();
				}
				C_mli(pointer_size);
			}
			C_ads(pointer_size);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_packed = (etp == char_type);
			break;
		}

		if (nd->nd_left->nd_class == Call)
			CodePExpr(nd->nd_left);
		else
		{
			CodeDesig(nd->nd_left, ds);
			CodeAddress(ds);
		}
		CodePExpr(nd->nd_right);

		if( options['R'] && !options['A'] && !IsConformantArray(tp)
		    && nd->nd_right->nd_type->tp_size <= word_size
		    && word_size == pointer_size )	{
			/* Without range checks the element's address is plain
			 * arithmetic: base + index * size - low * size; no
			 * descriptor and no lar/sar/aar in the runtime.
			 */
			arith lo, hi;

			getbounds(IndexType(tp), &lo, &hi);
			if( tp->arr_elsize != 1 )	{
				C_loc(tp->arr_elsize);
				C_mli(word_size);
			}
			C_ads(word_size);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = - lo * tp->arr_elsize;
			ds->dsg_packed = IsPacked(tp);
			break;
		}

		/* Now load address of descriptor
		*/
		if( IsConformantArray(tp) )	{
			if( tp->arr_sclevel < proclevel )	{
				C_lxa((arith) (proclevel - tp->arr_sclevel));
				C_adp(tp->arr_cfdescr);
			}
			else
				C_lal(tp->arr_cfdescr);
		}
		else
			C_lae_dlb(ArrDescr(tp), (arith) 0);

		if( options['A'] ) {
			C_cal("_rcka");
		}
		ds->dsg_kind = DSG_INDEXED;
		ds->dsg_packed = IsPacked(tp);
		break;
	}

	case Cast:
		CodeDesig(nd->nd_right, ds);
		break;

	case Arrow:
		assert(nd->nd_symb == '^');

		if( nd->nd_right->nd_type->tp_fund == T_FILE )	{
			CodeDAddress(nd->nd_right);
			C_cal("_wdw");
			C_asp(pointer_size);
			C_lfr(pointer_size);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_packed = 1;
			break;
		}

		if (nd->nd_right->nd_class == Call || nd->nd_right->nd_class == Uoper)
		{
			/* Pointer-returning call or pointer typecast: pLongInt(@s[i])^ */
			CodePExpr(nd->nd_right);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_packed = T51Narrow(nd->nd_type);
			break;
		}

		CodeDesig(nd->nd_right, ds);
		switch(ds->dsg_kind) {
		case DSG_LOADED:
			ds->dsg_kind = DSG_PLOADED;
			break;

		case DSG_INDEXED:
		case DSG_PLOADED:
		case DSG_PFIXED:
			CodeValue(ds, nd->nd_right->nd_type);
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			break;

		case DSG_FIXED:
			ds->dsg_kind = DSG_PFIXED;
			break;

		default:
			crash("(CodeDesig) Uoper");
		}
		/* Turbo51: a byte-sized type is one byte where a pointer
		 * reaches it (lookup.c, T51Bytes) */
		ds->dsg_packed = T51Narrow(nd->nd_type);
		break;
		
	default:
		crash("(CodeDesig) class");
	}
}
