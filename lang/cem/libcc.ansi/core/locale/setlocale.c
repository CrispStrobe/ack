/*
 * setlocale - set the programs locale
 */
/* $Id$ */

#include <locale.h>
#include <string.h>

struct lconv _lc;

char* setlocale(int category, const char* locale)
{
	if (category < LC_ALL || category > LC_MONETARY)
		return NULL;
	if (!locale)
		return "C";
	if (*locale && strcmp(locale, "C"))
		return (char*)NULL;

	return "C";
}
