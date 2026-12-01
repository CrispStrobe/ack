#
 mes 2,EM_WSIZE,EM_PSIZE
 exp $write
 pro $write,0
#if EM_WSIZE == EM_PSIZE
 lol EM_WSIZE+EM_PSIZE
 loc EM_WSIZE
 loc EM_PSIZE
 ciu
#else
 ; C size_t and ssize_t have pointer width, including the EM 2/4 model.
 lal EM_WSIZE+EM_PSIZE
 loi EM_PSIZE
#endif
 lal 0
 loi EM_WSIZE+EM_PSIZE
 loc 4
 mon
 zne *1
 loc EM_PSIZE
 loc EM_PSIZE
 cui
 bra *2
1
 ste errno
 loc -1
#if EM_WSIZE != EM_PSIZE
 loc EM_WSIZE
 loc EM_PSIZE
 cii
#endif
2
 ret EM_PSIZE
 end
