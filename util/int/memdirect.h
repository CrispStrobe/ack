/*
    Direct unchecked memory access
*/

/* $Id$ */

/*	The set of macros is neither systematic nor exhaustive; its contents
    were suggested by expediency rather than by completeness.
*/

/* Loading from memory */

/*  Pointer-sized slots are not decoded here: a two-or-four-byte macro cannot
    read a wider slot and cannot know whether the bytes exist.  Every reader
    of a pointer slot (execution and diagnostics alike) goes through
    ptrslot_load() in ptrslot.h; the diagnostic views call the extent-checked
    wrappers in diagslot.h.  The macros below keep the legacy word and line
    number widths only.
*/

#define w_in_stack(a)                                                                              \
	((wsize == 2) ? (btol(stack_loc(a)) + btos(stack_loc(a + 1)) * 256L)                          \
	              : ((btol(stack_loc(a)) | (btol(stack_loc(a + 1)) << 8)                            \
	                  | (btol(stack_loc(a + 2)) << 16)) + btos(stack_loc(a + 3)) * 16777216L))

#define w_in_data(a)                                                                               \
	((wsize == 2) ? (btol(data_loc(a)) + btos(data_loc(a + 1)) * 256L)                             \
	              : ((btol(data_loc(a)) | (btol(data_loc(a + 1)) << 8)                             \
	                  | (btol(data_loc(a + 2)) << 16)) + btos(data_loc(a + 3)) * 16777216L))

#define w_in_FRA(a)                                                                                \
	((wsize == 2) ? (btol(FRA[a]) + btos(FRA[a + 1]) * 256L)                                       \
	              : ((btol(FRA[a]) | (btol(FRA[a + 1]) << 8) | (btol(FRA[a + 2]) << 16))           \
	                 + btos(FRA[a + 3]) * 16777216L))

#define LIN_in_stack(a)                                                                            \
	((LINSIZE == 2) ? (btol(stack_loc(a)) | (btol(stack_loc(a + 1)) << 8))                         \
	                : (btol(stack_loc(a)) | (btol(stack_loc(a + 1)) << 8)                          \
	                   | (btol(stack_loc(a + 2)) << 16) | (btol(stack_loc(a + 3)) << 24)))
