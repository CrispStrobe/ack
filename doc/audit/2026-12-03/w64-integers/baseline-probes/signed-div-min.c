#include <stdio.h>
int main(void){volatile long long x=(-9223372036854775807LL-1LL),y=(-9223372036854775807LL-1LL); printf("%lld %lld\n",x/y,x%y);return 0;}
