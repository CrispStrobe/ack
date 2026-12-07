/* $Id$ */
/*
 * (c) copyright 1983 by the Vrije Universiteit, Amsterdam, The Netherlands.
 *
 *          This product is part of the Amsterdam Compiler Kit.
 *
 * Permission to use, sell, duplicate or disclose this software must be
 * obtained in writing. Requests for such permissions may be sent to
 *
 *      Dr. Andrew S. Tanenbaum
 *      Wiskundig Seminarium
 *      Vrije Universiteit
 *      Postbox 7161
 *      1007 MC Amsterdam
 *      The Netherlands
 *
 */

/* Turbo Pascal assign(f, name).
 *
 * The name is remembered here rather than in the file record, so that a
 * file variable that has never been assigned keeps working as an anonymous
 * file (reset/rewrite create a temporary file, as ISO 7185 asks).  A name is
 * copied, because the caller's string is not zero-terminated and may be a
 * read-only character string.
 */

#include "pc.h"

#define	NASG	4		/* files that can have a name */
#define	NLEN	80		/* longest file name, including the '\0' */

static struct file* asg_file[NASG];
static char asg_name[NASG][NLEN];

void _pasn(struct file* f, char* s, int len)
{
	int i, j;

	for (i = 0; i < NASG; i++)
		if (asg_file[i] == f)
			break;
	if (i == NASG)
	{
		for (i = 0; i < NASG; i++)
			if (asg_file[i] == 0)
				break;
		if (i == NASG)		/* no room: recycle the first entry */
			i = 0;
		asg_file[i] = f;
	}
	if (len < 0)
		len = 0;
	if (len > NLEN - 1)
		len = NLEN - 1;
	for (j = 0; j < len; j++)
		asg_name[i][j] = s[j];
	asg_name[i][len] = '\0';
	f->fname = asg_name[i];
}

/* The name assigned to "f", or 0 when it has none. */
char* _pasg_name(struct file* f)
{
	int i;

	for (i = 0; i < NASG; i++)
		if (asg_file[i] == f)
			return asg_name[i];
	return 0;
}
