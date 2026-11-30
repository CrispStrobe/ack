#
#include <em_mon.h>

 mes 2,EM_WSIZE,EM_PSIZE
#ifdef __emvm
 exp $open
 pro $open,0
 lal 0
 loi EM_WSIZE+EM_PSIZE
 loc 5
#else
 exp $_em_open
 pro $_em_open,0
 lal 0
 loi 2*EM_WSIZE+EM_PSIZE
 loc EM_MON_OPEN
#endif
 mon
 zeq *1
 ste errno
 loc -1
1
 ret EM_WSIZE
 end
