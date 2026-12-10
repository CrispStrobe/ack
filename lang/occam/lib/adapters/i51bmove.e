#
 mes 2,EM_WSIZE,EM_PSIZE
; block_move from misc.e, a member of its own on i51

 exp $block_move
 pro $block_move, 0
 lal EM_PSIZE
 loi EM_PSIZE
 lal 2*EM_PSIZE
 loi EM_PSIZE

 lal 0
 loi EM_PSIZE
 loc EM_PSIZE
 loc EM_WSIZE
 cuu
 bls EM_WSIZE
 ret 0
 end 0
