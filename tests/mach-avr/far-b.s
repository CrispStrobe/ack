! Code in a separate section, so that led can be told to place it far away.
! led merges sections by their *position* in each module's section table, so
! the empty .text at the start keeps .rom at index 1 here as well.

	.sect .text
	.sect .rom
	.define b_func

b_func:
	ret
