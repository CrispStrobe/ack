#include <stdio.h>
int main(void){volatile unsigned long long x=0xffffffffffffffffULL,y=0x8000000000000000ULL; printf("%016llx %016llx\n",x/y,x%y);return 0;}
