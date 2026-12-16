/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory,
 *  in the file "Copyright".
 *
 */
#ifndef CODE_H_
#define CODE_H_

#include "em_arith.h"
#include "em_label.h"

struct def;
struct node;
struct type;
struct desig;

void routine_label(struct def * df);
void CodeStatementLine(char *file, unsigned int line);
void RomString(struct node *nd);
void RomReal(struct node *nd);
void BssVar(void);
void BssVarUntil(struct def *stop);
void CodeTypedConstData(struct def *df, struct node *init);
void CodeDynArrLit(struct node *left, struct node *right);
void CodeStrSliceAssign(struct node *dst, struct node *lo, struct node *hi, struct node *rhs);

/* Turbo/FPC for..in loop state */
struct forinstate {
	struct node *fi_var;
	struct node *fi_cont;
	arith fi_idx;
	arith fi_hi;
	arith fi_ptr;
	arith fi_settmp;
	arith fi_setsz;
	label fi_top;
	label fi_next;
	label fi_exit;
	int fi_isset;
	int fi_ok;
};
int ChkForInStat(struct node *var, struct node *cont);
void CodeBeginForIn(struct forinstate *st, struct node *var, struct node *cont);
void CodeEndForIn(struct forinstate *st);
void EndForInStat(struct node *var);
arith CodeBeginBlock(struct def *df);
void CodeEndBlock(struct def *df, arith StackAdjustment);
void RegisterImportedUnit(const char *name);
void CodeBeginUnitProc(struct def *df, const char *prefix, const char *unitname);
extern int compiling_unit;
extern int unit_private;
int IsUnitQualifier(const char *name);
void SetOwnUnitName(const char *name);
void CodeEndUnitInit(struct def *df);
void CodeExpr(struct node *nd, struct desig *ds,
		label true_label);
void CodeCall(struct node *nd);
void RangeCheck(struct type *tpl, struct type *tpr);

/*	Generate code to push the value of the expression "nd"
    on the stack.
*/
void CodePExpr(struct node *nd);

/*	Generate code to push the address of the designator "nd"
    on the stack.
 */
void CodeDAddress(struct node *nd);

/*	Generate code to store the expression on the stack
	into the designator "nd".
 */
void CodeDStore(struct node *nd);

/*	Generate code for a Turbo Pascal string assignment: copy "right" into
	the string variable "left", truncating to its capacity and setting the
	length byte.
 */
void CodeStrAssign(struct node *left, struct node *right);
void CodeStrAppend(struct node *left, struct node *right);
void CodeCharArrAssign(struct node *left, struct node *right);

/*	Save the address on top of the stack in the compiler temporary "tmp",
	and push it again.  Used where an address is needed twice.
 */
void CodeAddrToTmp(arith tmp);
void CodeAddrFromTmp(arith tmp);

/* Loops, for the Turbo Pascal break and continue procedures */
struct loopstate {
	int ls_depth;
	label ls_break, ls_continue;
};
extern int LoopDepth;			/* nesting depth of loops */
extern label BreakLabel, ContinueLabel;	/* 0 until needed */
void EnterLoop(struct loopstate *save, label cont);
void LeaveLoop(struct loopstate *save);

/* FPC/Delphi try..except / try..finally state */
struct trystate {
	arith ts_spoff;
	arith ts_rethrow;
	label ts_handler;
	label ts_end;
	label ts_descr;
	int ts_isfinally;
};
void CodeTryBegin(struct trystate *ts);
void CodeTryExcept(struct trystate *ts);
void CodeTryFinally(struct trystate *ts);
void CodeTryEnd(struct trystate *ts);
void CodeRaise(struct node *expp);

/* Generate code to convert long to int */
void Long2Int(void);
/* Generate code to convert int to long */
void Int2Long(void);
/* Generate code to convert int to real */
void Int2Real(arith size);
/* Generate code to convert real to int */
void Real2Int(void);





#endif /* CODE_H_ */
