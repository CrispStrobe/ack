/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * The heap.  sbrk() must hand out one growing, contiguous region, and on
 * Windows there is no brk(2): memory comes from VirtualAlloc in whole pages.
 *
 * So reserve a large address range once (a reservation costs address space,
 * not memory) and commit it in chunks as sbrk() walks through it.  That gives
 * malloc() the contiguous memory it expects, and a program that allocates
 * nothing never commits a page.
 */

#define HEAP_RESERVE (64UL * 1024 * 1024) /* address space only */
#define HEAP_CHUNK (64UL * 1024) /* committed at a time */

#define OUT_OF_MEMORY (void*)-1 /* sbrk returns this on failure */

static char* heap; /* start of the reserved region */
static char* used; /* end of what sbrk has handed out */
static char* committed; /* end of what VirtualAlloc has committed */

/* Make at least [heap, end) accessible, reserving the heap on first use. */

static int commit_to(char* end)
{
	if (heap == NULL)
	{
		heap = k32_VirtualAlloc(NULL, HEAP_RESERVE, WIN32_MEM_RESERVE, WIN32_PAGE_READWRITE);
		if (heap == NULL)
			return -1;
		used = heap;
		committed = heap;
	}

	if (end < heap || end > heap + HEAP_RESERVE)
		return -1;

	while (committed < end)
	{
		if (k32_VirtualAlloc(committed, HEAP_CHUNK, WIN32_MEM_COMMIT, WIN32_PAGE_READWRITE)
		    == NULL)
			return -1;
		committed += HEAP_CHUNK;
	}

	return 0;
}

int brk(void* end)
{
	if (commit_to(end) != 0)
		return -1;
	used = end;
	return 0;
}

void* sbrk(int increment)
{
	char* old;

	if (commit_to(used + 1) != 0)
		return OUT_OF_MEMORY;

	old = used;

	if (increment == 0)
		return old;
	if (increment < 0)
	{
		if ((unsigned long)-increment > (unsigned long)(old - heap))
			return OUT_OF_MEMORY;
		used = old + increment;
		return old;
	}

	if (commit_to(old + increment) != 0)
		return OUT_OF_MEMORY;

	used = old + increment;
	return old;
}
