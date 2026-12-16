/*
    AB_list[s] holds the actual base of stack frame  s; this
    is the highest stack pointer of frame  s-1.
    Segments have the following numbers:
        -2			DATA_SEGMENT
        -1			HEAP_SEGMENT
        0, 1, .., curr_frame	stackframes
    Note that  AB_list[s] increases for decreasing s.
*/

/* $Id$ */

#include "segcheck.h"
#include "segment.h"
#include "global.h"
#include "mem.h"
#include "alloc.h"

#ifdef SEGCHECK

#define ABLISTSIZE 100L /* initial AB_list size */

#define DATA_SEGMENT -2
#define HEAP_SEGMENT -1

static struct frame_entry
{
	ptr ab;
	long procedure;
	size argument_bytes;
} *AB_list;
static size frame_limit;
static size curr_frame;

/** Allocate space for AB_list & initialize frame variables */
void init_AB_list(void)
{
	frame_limit = ABLISTSIZE;
	curr_frame = 0L;
	AB_list = (struct frame_entry*)Malloc(frame_limit * sizeof(*AB_list), "AB_list");
	AB_list[curr_frame] = (struct frame_entry){AB, -1, 0};
}

void push_frame(ptr p, long procedure, size argument_bytes)
{
	if (++curr_frame == frame_limit)
	{
		frame_limit = allocfrac(frame_limit);
		AB_list = (struct frame_entry*)Realloc((char*)AB_list, frame_limit * sizeof(*AB_list), "AB_list");
	}
	AB_list[curr_frame] = (struct frame_entry){p, procedure, argument_bytes};
}

size frame_argument_bytes(void)
{
	const struct frame_entry* frame = &AB_list[curr_frame];
	return frame->ab == AB && frame->procedure == PI ? frame->argument_bytes : 0;
}

void pop_frames(void)
{
	while (AB_list[curr_frame].ab < AB)
	{
		curr_frame--;
	}
}

int ptr2seg(ptr p)
{
	int s;

	if (in_gda(p))
	{
		s = DATA_SEGMENT;
	}
	else if (!in_stack(p))
	{
		s = HEAP_SEGMENT;
	}
	else
	{
		for (s = curr_frame; s > 0; s--)
		{
			if (AB_list[s].ab > p)
				break;
		}
	}
	return s;
}

#else /* SEGCHECK */

void init_AB_list(void)
{
}

void push_frame(ptr p, long procedure, size argument_bytes)
{
	(void)p;
	(void)procedure;
	(void)argument_bytes;
}

size frame_argument_bytes(void) { return 0; }

void pop_frames(void)
{
}

#endif /* SEGCHECK */
