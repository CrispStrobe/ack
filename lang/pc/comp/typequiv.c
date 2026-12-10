/* T Y P E   E Q U I V A L E N C E */

/*	Routines for testing type equivalence & type compatibility.
*/

#include    "parameters.h"
#include	"debug.h"

#include	<stdlib.h>
#include	<assert.h>
#include	<em_arith.h>
#include	<em_label.h>

#include	"LLlex.h"
#include	"def.h"
#include	"main.h"
#include	"node.h"
#include	"type.h"
#include	"error.h"
#include	"typequiv.h"
#include	"oop.h"

int TstTypeEquiv(struct type *tp1, struct type *tp2)
{
	/*	test if two types are equivalent.
	*/
	if (tp1 == tp2 || tp1 == error_type || tp2 == error_type)
		return 1;
	if (IsDynArray(tp1) && IsDynArray(tp2))
		return TstTypeEquiv(tp1->arr_elem, tp2->arr_elem);
	if (!options['s'] && IsTurboString(tp1) && IsTurboString(tp2))
		return TurboStringCap(tp1) == TurboStringCap(tp2);
	if (!options['s'] &&
	    ((tp1->tp_fund == T_PROCEDURE && tp2->tp_fund == T_PROCEDURE) ||
	     (tp1->tp_fund == T_FUNCTION && tp2->tp_fund == T_FUNCTION)))
		return TstProcEquiv(tp1, tp2);
	return 0;
}

arith IsString(struct type *tp)
{
	/* string = packed array[1..ub] of char and ub > 1 */
	if( tp->tp_fund & T_STRINGCONST ) return tp->tp_psize;

	if( IsConformantArray(tp) ) return 0;

	if( tp->tp_fund & T_ARRAY && IsPacked(tp) &&
					tp->arr_elem == char_type )	{
		arith lb, ub;

		if( BaseType(IndexType(tp)) != int_type ) return 0;
		getbounds(IndexType(tp), &lb, &ub);
		return (lb == 1 && ub > 1) ? ub : (arith) 0;
	}
	return (arith) 0;
}

arith IsCharArray(struct type *tp)
{
	/* Turbo/FPC/Extended Pascal: fixed array[lo..hi] of char (packed or unpacked,
	 * excluding Turbo ShortString and conformant/dynamic arrays).
	 * Returns element count (>= 1) or 0.
	 */
	arith lb, ub;

	if( options['s'] ) return 0;
	if( !tp || tp->tp_fund != T_ARRAY || IsTurboString(tp)
	    || IsDynArray(tp) || IsConformantArray(tp) )
		return 0;
	if( tp->arr_elem != char_type )
		return 0;
	if( !bounded(IndexType(tp)) )
		return 0;
	getbounds(IndexType(tp), &lb, &ub);
	return (ub >= lb) ? (ub - lb + 1) : (arith) 0;
}

int TstStrCompat(struct type *tp1, struct type *tp2)
{
	/*	test if two types are compatible string-types.
	*/

	arith ub1, ub2;

	ub1 = IsString(tp1);
	ub2 = IsString(tp2);

	if( !ub1 || !ub2 ) return 0;
	else
		return ub1 == ub2;
}

int TstCompat(struct type *tp1, struct type *tp2)
{
	/*	test if two types are compatible. ISO 6.4.5
	*/

	/* clause a */
	if( TstTypeEquiv(tp1, tp2) ) return 1;

	/* Turbo Pascal: any two string types are compatible, whatever their
	 * capacities; the assignment truncates.
	 */
	if( IsTurboString(tp1) && IsTurboString(tp2) ) return 1;

	/* clause d */
	if( TstStrCompat(tp1, tp2) ) return 1;

	/* type of NIL is compatible with every pointertype, and Turbo/FPC
	 * untyped "pointer" is compatible with every pointer type.
	 */
	if( tp1->tp_fund & T_POINTER && tp2->tp_fund & T_POINTER )
		return tp1 == tp2 || tp1 == nil_type || tp2 == nil_type ||
			(gen_pointer_type && (tp1 == gen_pointer_type || tp2 == gen_pointer_type)) ||
			(!options['s'] && PointedtoType(tp1) == PointedtoType(tp2)) ||
			(!options['s'] && (oop_derived(tp2, tp1) || oop_derived(tp1, tp2)));

	/* an object may be assigned to a variable of an ancestor type */
	if( !options['s'] && oop_derived(tp2, tp1) ) return 1;

	/* Turbo/FPC dynamic arrays and procedural types are compatible with NIL and untyped pointer. */
	if( (IsDynArray(tp1) && (tp2 == nil_type || (gen_pointer_type && tp2 == gen_pointer_type))) ||
	    (IsDynArray(tp2) && (tp1 == nil_type || (gen_pointer_type && tp1 == gen_pointer_type))) )
		return 1;
	if( !options['s'] &&
	    (((tp1->tp_fund & T_ROUTINE) && (tp2 == nil_type || (gen_pointer_type && tp2 == gen_pointer_type))) ||
	     ((tp2->tp_fund & T_ROUTINE) && (tp1 == nil_type || (gen_pointer_type && tp1 == gen_pointer_type)))) )
		return 1;

	/* clause c */
	/* if both types are sets then both must be packed or not,
	 * except a set-constructor denotes a canonical set compatible
	 * with both packed and unpacked set types (ISO 7185 6.7.1).
	 */
	if( tp1->tp_fund & T_SET && tp2->tp_fund & T_SET )	{
		if( tp1 == emptyset_type || tp2 == emptyset_type )
			return 1;
		if( IsPacked(tp1) != IsPacked(tp2) &&
		    !((tp1->tp_flags | tp2->tp_flags) & T_SETCONST) )
			return 0;
		if( TstCompat(ElementType(tp1), ElementType(tp2)) )	{
			/*
			if( ElementType(tp1) != ElementType(tp2) )
				warning("base-types of sets not equal");
			*/
			return 1;
		}
		else return 0;
	}

	/* no clause, just check for longs and ints */
	/* BaseType is used in case of array indexing */
	if ((BaseType(tp1) == int_type && tp2 == long_type) ||
			(tp1 == long_type && BaseType(tp2) == int_type))
		return 1;


	/* clause b */
	tp1 = BaseType(tp1);
	tp2 = BaseType(tp2);

	return tp1 == tp2;
}

int TstAssCompat(struct type *tp1, struct type *tp2)
{
	/*	test if two types are assignment compatible. ISO 6.4.6
	*/

	/* clauses a, c, d and e */
	if( TstCompat(tp1, tp2) )
		return !(tp1->tp_flags & T_HASFILE);

	/* clause b */
	if( tp1 == real_type )
		return BaseType(tp2) == int_type || BaseType(tp2) == long_type;

	/* Turbo Pascal: a character string or a single character may be
	 * assigned to a string variable, and one string variable to another,
	 * whatever their lengths; the value is truncated to the capacity.
	 */
	if( IsTurboString(tp1) &&
	    (tp2->tp_fund == T_STRINGCONST || tp2->tp_fund == T_CHAR
	     || IsCharArray(tp2)) ) return 1;

	/* Turbo/FPC/Extended Pascal: string literal, char, or ShortString may be
	 * assigned to a fixed array[lo..hi] of char (packed or unpacked), space-padded.
	 */
	if( !options['s'] && IsCharArray(tp1) &&
	    (tp2->tp_fund == T_STRINGCONST || tp2->tp_fund == T_CHAR
	     || IsTurboString(tp2) || IsCharArray(tp2)) ) return 1;

	return 0;
}

int TstParEquiv(struct type *tp1, struct type *tp2)
{
	/*	Test if two parameter types are equivalent.  ISO 6.6.3.6
	*/
	
	return
		   TstTypeEquiv(tp1, tp2)
		||
		   (
		     IsConformantArray(tp1)
		   &&
		     IsConformantArray(tp2)
		   &&
		     IsPacked(tp1) == IsPacked(tp2)
		   &&
		     TstTypeEquiv(IndexType(tp1), IndexType(tp2))
		   &&
		     TstParEquiv(tp1->arr_elem, tp2->arr_elem)
		   )
		||
		   (
		     (
		      (tp1->tp_fund == T_PROCEDURE && tp2->tp_fund == T_PROCEDURE)
		     ||
		      (tp1->tp_fund == T_FUNCTION && tp2->tp_fund == T_FUNCTION)
		     )
		   &&
		     TstProcEquiv(tp1, tp2)
		   );
}

int TstProcEquiv(struct type *tp1, struct type *tp2)
{
	/*	Test if two procedure types are equivalent. ISO 6.6.3.6
	*/
	struct paramlist *p1, *p2;

	/* First check if the result types are equivalent
	*/
	if( !TstTypeEquiv(ResultType(tp1), ResultType(tp2)) )
		return 0;

	p1 = ParamList(tp1);
	p2 = ParamList(tp2);

	/* Now check the parameters
	*/
	while( p1 && p2 )	{
		if( IsVarParam(p1) != IsVarParam(p2) ||
		    (options['s'] && p1->par_sec_start != p2->par_sec_start) ||
		    !TstParEquiv(TypeOfParam(p1), TypeOfParam(p2)) ) return 0;
		p1 = p1->next;
		p2 = p2->next;
	}

	/* Here, at least one of the parameterlists is exhausted.
	   Check that they are both.
	*/
	return p1 == p2;
}

int TstParCompat(struct type *formaltype, struct type *actualtype,
	int VARflag, struct node *nd, int new_par_section)
{
	/*	Check type compatibility for a parameter in a procedure call.
	*/


	if(
		TstTypeEquiv(formaltype, actualtype)
	    ||
		( !options['s'] && oop_derived(actualtype, formaltype) )
	    ||
		( !VARflag && TstAssCompat(formaltype, actualtype) )
	    ||
		(  formaltype->tp_fund == T_FUNCTION
		 &&
		   actualtype->tp_fund == T_FUNCTION
		 &&
		   TstProcEquiv(formaltype, actualtype)
		)
	    ||
		(  formaltype->tp_fund == T_PROCEDURE
		 &&
		   actualtype->tp_fund == T_PROCEDURE
		 &&
		   TstProcEquiv(formaltype, actualtype)
		)
	    ||
		(  IsConformantArray(formaltype)
		&&
		   TstConform(formaltype, actualtype, new_par_section)
		)
	    ||
		( !options['s']
		&& IsDynArray(formaltype)
		&& actualtype->tp_fund == T_ARRAY
		&& !IsDynArray(actualtype)
		&& !IsConformantArray(actualtype)
		&& !IsTurboString(actualtype)
		&& actualtype->arr_elsize == formaltype->arr_elsize
		&& TstTypeEquiv(formaltype->arr_elem, actualtype->arr_elem)
		)
	) {
		if( !VARflag && IsConformantArray(actualtype) )	{
			/* ISO 7185 6.6.3.7.2: a conformant-array parameter
			 * cannot be passed as an actual value conformant-array parameter.
			 */
			return 0;
		}
		return 1;
	}
	else return 0;
}

int TstConform(struct type *formaltype, struct type * actualtype, int new_par_section)
{
	/*	Check conformability (ISO 6.6.3.8).

		Do as much checking on indextypes as possible.
	*/

	struct type *formalindextp, *actualindextp;
	arith flb, fub, alb, aub;
	static struct type *lastactual;

	if( !new_par_section )
		/* actualparameters of one conformant-array-specification
		   must be equal
		*/
		return TstTypeEquiv(actualtype, lastactual);

	lastactual = actualtype;

	if( actualtype->tp_fund == T_STRINGCONST )	{
		/* ISO 6.6.3.7.2 / 6.1.7: string constant is packed array [1..n] of char */
		if( !IsPacked(formaltype) )
			return 0;
		actualindextp = int_type;
		alb = 1;
		aub = actualtype->tp_psize;
	}
	else if( actualtype->tp_fund == T_ARRAY )	{
		/* clause (d) */
		if( IsPacked(actualtype) != IsPacked(formaltype) )
			return 0;
		actualindextp = IndexType(actualtype);
		if( bounded(actualindextp) )
			getbounds(actualindextp, &alb, &aub);
	}
	else
		return 0;

	formalindextp = IndexType(formaltype);

	/* clause (a) */
	if( !TstCompat(actualindextp, formalindextp) )
		return 0;

	/* clause (b) */
	if( bounded(actualindextp) ||
			actualtype->tp_fund == T_STRINGCONST ) {
		/* test was necessary because the actual type could be confor-
		   mant !!
		*/
		if( bounded(formalindextp) )	{
			getbounds(formalindextp, &flb, &fub);
			if( alb < flb || aub > fub )
				return 0;
		}
	}

	/* clause (c) */
	if( actualtype->tp_fund == T_STRINGCONST )
		return !IsConformantArray(formaltype->arr_elem)
			&& TstTypeEquiv(char_type, formaltype->arr_elem);
	if( !IsConformantArray(formaltype->arr_elem) )
		return TstTypeEquiv(actualtype->arr_elem, formaltype->arr_elem);
	else
		return TstConform(formaltype->arr_elem, actualtype->arr_elem,
							       new_par_section);
}
