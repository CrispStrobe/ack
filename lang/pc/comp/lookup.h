/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory,
 *  in the file "Copyright".
 *
 */
#ifndef LOOKUP_H_
#define LOOKUP_H_

struct def;
struct idf;
struct scope;
struct node;

void remove_def(struct def *df);

/*	Look up a definition of an identifier in scope "scope".
	Make the "def" list self-organizing.
	Return a pointer to its "def" structure if it exists,
	otherwise return NULL.
*/
struct def *lookup(struct idf *id, struct scope *scope, long inuse);

/*	Look for an identifier in the visibility range started by "vis".
	If it is not defined create a dummy definition and
	if give_error is set, give an error message.
*/
struct def *lookfor(struct node *id, struct scopelist *vis, int give_error);

/* Turbo51: the SFR window address of the 8051 direct address addr */
arith t51_sfr_addr(arith addr);
struct string;
void CodeAsm(struct string *str, unsigned int lineno);
struct def *t51_lookup(const char *name);
int T51DriverKind(struct def *df);
char *T51DriverName(struct def *df);
void T51EmitDrivers(void);
char *T51FwdName(struct def *df, const char *op);
void T51BindForward(struct def *df, arith addr, int bit);
struct type;
int T51Bytes(void);
int T51Narrow(struct type *tp);

#endif /* LOOKUP_H_ */
