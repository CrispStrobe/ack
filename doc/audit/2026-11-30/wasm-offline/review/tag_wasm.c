#include "em_arith.h"
int original(arith lb, arith ub) { return ub < lb || ub - lb >= 65536; }
int fixed(arith lb, arith ub) { return ub < lb || (unsigned long)ub - (unsigned long)lb >= 65536UL; }
int arithbytes(void) { return sizeof(arith); }
