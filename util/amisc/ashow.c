/*
 * show - make the contents of an ACK object file human readable.
 */

#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include "object.h"
#include "out.h"

#define OK 0 /* Return value of gethead if Orl Korekt. */
#define BMASK 0xFF /* To extract least significant 8 bits from an int. */

/* Forward declarations */
static void show(struct outhead*);
static void showflags(unsigned int);
static void showsect(void);
static void showrelo(void);
static void showname(struct outname*);
static char* myalloc(size_t);
static void error(char*, ...);

/* ARGSUSED */
int main(int argc, char** argv)
#define prog argv[0]
{
	char** arg = argv;
	struct outhead header;
	int status = EXIT_SUCCESS;

	while (*++arg)
	{
		if (!rd_open(*arg))
		{
			error("%s: cannot read %s\n", prog, *arg);
			status = EXIT_FAILURE;
			continue;
		}
		rd_ohead(&header);
		if (BADMAGIC(header))
		{
			error("%s: %s not an ACK object file\n", prog, *arg);
			status = EXIT_FAILURE;
		}
		else
		{
			printf("%s:\n", *arg);
			show(&header);
		}
		rd_close();
	}
	return status;
}

/*
 * Read an ACK object file from `fp' and show it in a human readable way.
 * NB. The header has already been read and is in the struct outhead `headp'
 * points to.
 */
static void show(struct outhead* headp)
{
	int i;
	struct outname* np;
	struct outname* name; /* Dynamically allocated name-array. */
	char* string; /* Base of string area. */
	uint64_t char_off;

	printf("Version %d\n", headp->oh_stamp);
	showflags((unsigned)headp->oh_flags);
	/*
	 * Show all sections.
	 */
	for (i = 0; i < headp->oh_nsect; i++)
	{
		printf("Section %d:\n", i);
		showsect();
	}
	/*
	 * Show relocation information.
	 */
	for (i = 0; i < headp->oh_nrelo; i++)
	{
		printf("Relocation record %d:\n", i);
		showrelo();
	}
	/*
	 * We get all struct outname's and the strings in core first.
	 */
#if SIZE_MAX <= UINT32_MAX
	if (headp->oh_nchar >= SIZE_MAX)
	{
		error("Out of core\n");
		exit(EXIT_FAILURE);
	}
#endif
	name = (struct outname*)myalloc((size_t)headp->oh_nname * sizeof(struct outname));
	string = myalloc((size_t)headp->oh_nchar + 1);
	rd_name(name, headp->oh_nname);
	char_off = (uint64_t)OFF_CHAR(*headp);
	for (np = &name[0]; np < &name[headp->oh_nname]; np++)
	{
		if (np->on_foff != 0)
		{
			uint64_t foff = (uint64_t)(unsigned long)np->on_foff;
			if (foff < char_off || foff - char_off >= (uint64_t)headp->oh_nchar)
			{
				np->on_mptr = "????";
			}
			else
				np->on_mptr = string + (size_t)(foff - char_off);
		}
		else
			np->on_mptr = NULL; /* A zero long need not clear the whole pointer. */
	}
	/*
	 * Transfer strings from file to core.
	 */
	rd_string(string, headp->oh_nchar);
	string[headp->oh_nchar] = '\0';
	/*
	 * Now we can show all names.
	 */
	for (np = &name[0]; np < &name[headp->oh_nname]; np++)
	{
		/* In C99 this should be "%td" but we are in ANSI C89,
		 * so we typecast explicitly to int here.
		 */
		printf("Name %d:\n", (int)(np - name));
		showname(np);
	}
	free(name);
	free(string);
}

/*
 * Show flags from header.
 */
static void showflags(unsigned int flagword)
{
	if (flagword & HF_LINK)
		printf("unresolved references left\n");
}

/*
 * Show a section.
 */
static void showsect(void)
{
	struct outsect section;

	rd_sect(&section, 1);
	printf("\tstartaddress in machine\t0x%lX\n", (unsigned long)section.os_base);
	printf("\tsection size in machine\t0x%lX\n", (unsigned long)section.os_size);
	printf("\tstartaddress in file\t0x%lX\n", (unsigned long)section.os_foff);
	printf("\tsection size in file\t0x%lX\n", (unsigned long)section.os_flen);
	printf("\tsection alignment\t%lu\n", (unsigned long)section.os_lign);
}

/*
 * Show a relocation record.
 */
static void showrelo(void)
{
	struct outrelo relrec;

	rd_relo(&relrec, 1);
	switch (relrec.or_type & RELSZ)
	{
		case RELO1:
			printf("	1 byte\n");
			break;
		case RELO1HI:
			printf("	high byte of address\n");
			break;
		case RELO2:
			printf("\t2 bytes\n");
			break;
		case RELO2HI:
			printf("\ttop 2 bytes of result\n");
			break;
		case RELO2HISAD:
			printf("\ttop 2 bytes of result, sign adjusted\n");
			break;
		case RELO4:
			printf("\t4 bytes\n");
			break;
		case RELOPPC:
			printf("\tPowerPC 26-bit address\n");
			break;
		case RELOPPC_LIS:
			printf("\tPowerPC lis instruction\n");
			break;
		case RELOVC4:
			printf("\tVideoCore IV address in 32-bit instruction\n");
			break;
		case RELOMIPS:
			printf("\tMIPS b or j instruction\n");
			break;
		case RELOAVR13:
			printf("\tAVR rjmp/rcall (12-bit word offset)\n");
			break;
		case RELOAVR7:
			printf("\tAVR branch (7-bit word offset)\n");
			break;
		case RELOAVRCALL:
			printf("\tAVR jmp/call (22-bit word address)\n");
			break;
		case RELOAVRLO8:
			printf("\tAVR lo8 of an address in an LDI\n");
			break;
		case RELOAVRHI8:
			printf("\tAVR hi8 of an address in an LDI\n");
			break;
		case RELOAVRLO8PM:
			printf("\tAVR lo8 of a code word address in an LDI\n");
			break;
		case RELOAVRHI8PM:
			printf("\tAVR hi8 of a code word address in an LDI\n");
			break;
		case RELOAVR8HI:
			printf("\tAVR hi8 of an address in one data byte\n");
			break;
		case RELOAVRPM:
			printf("\tAVR code word address in a data word\n");
			break;
		case RELOTHUMBBL:
			printf("\tThumb BL (split 24-bit offset)\n");
			break;
		case RELOARM:
			printf("\tARM mode b or bl instruction\n");
			break;
		default:
			printf("\tunknown relocation type %d\n", relrec.or_type & RELSZ);
			break;
	}
	if (relrec.or_type & RELPC)
		printf("\tpc relative\n");
	if (relrec.or_type & RELBR)
		printf("\tbytes reversed\n");
	if (relrec.or_type & RELWR)
		printf("\twords reversed\n");
	printf("\treferencing section\t%d\n", (relrec.or_sect & BMASK) - S_MIN);
	printf("\treferenced symbol index\t%d\n", relrec.or_nami);
	printf("\treferencing address\t%lu\n", (unsigned long)relrec.or_addr);
}

/*
 * Show the name in the struct `namep' points to.
 */
static void showname(struct outname* namep)
{
	if (namep->on_mptr)
		printf("\t%s\n", namep->on_mptr);
	else
		printf("\tno name\n");
	switch (namep->on_type & S_TYP)
	{
		case S_UND:
			printf("\tundefined\n");
			break;
		case S_ABS:
			printf("\tabsolute\n");
			break;
		case S_CRS:
			printf("\tcross reference\n");
			break;
		default:
			printf("\tin section %d\n", (namep->on_type & S_TYP) - S_MIN);
			break;
	}
	if (namep->on_type & S_EXT)
		printf("\texternal\n");
	if (namep->on_type & S_STB)
	{
		printf("\tstab 0x%x\n", namep->on_type >> 8);
		printf("\tdesc 0x%x\n", namep->on_desc);
	}
	else
		switch (namep->on_type & S_ETC)
		{
			case S_SCT:
				printf("\tsection name\n");
				break;
			case S_LIN:
				printf("\thll source line item\n");
				break;
			case S_FIL:
				printf("\thll source file item\n");
				break;
			case S_MOD:
				printf("\tass src file item\n");
				break;
			case S_COM:
				printf("\tcommon\n");
				break;
			case 0:
				break;
			default:
				printf("\tstab 0x%x\n", namep->on_type >> 8);
				printf("\tdesc 0x%x\n", namep->on_desc);
		}
	printf("\tvalue 0x%lX\n", (unsigned long)namep->on_valu);
}

/*
 * Core allocation via malloc() but fatal if no core.
 */
static char* myalloc(size_t u)
{
	char* rcp;

	rcp = malloc(u ? u : 1);
	if (rcp == (char*)NULL)
	{
		error("Out of core\n");
		exit(EXIT_FAILURE);
	}
	return rcp;
}

static void error(char* fmt, ...)
{
	fflush(stdout);
	/* Diagnostic print, no auto NL */
	va_list ap;
	va_start(ap, fmt);
	vfprintf(stderr, fmt, ap);
	va_end(ap);
}

void rd_fatal(void)
{
	error("Error in reading the object file\n");
	exit(1);
}
