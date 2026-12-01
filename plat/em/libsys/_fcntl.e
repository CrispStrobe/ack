#
#include <em_mon.h>

 mes 2,EM_WSIZE,EM_PSIZE
 exp $_em_fcntl
 pro $_em_fcntl,0
 lal 0
 loi 3*EM_WSIZE
 loc EM_MON_FCNTL
 mon
 zeq *1
 ste errno
 loc -1
1
 ret EM_WSIZE
 end 0
