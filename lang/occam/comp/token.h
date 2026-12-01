/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*	token.h		*/

extern struct token {
	long	t_lval;
	char	*t_sval;
	int	t_min_magnitude;	/* Decimal 2147483648 is valid only under unary -. */
} token;

extern int ind;
void repeat_token(int tk);
char * tokenname(int tk, int inst);
int tabulated(int oind, int ind);
