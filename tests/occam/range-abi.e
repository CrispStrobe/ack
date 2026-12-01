#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif
 mes 2,4,4

seen
 con 0
small
 rom -2,2
minimum
 rom -2147483648,-2147483647
maximum
 rom 2147483646,2147483647

 pro $handler,0
 lol 0
 loc 1
 bne *1
 ine seen
 lpi $handler
 sig
 asp 4
 ret 0
1
 loc 72
 cal $exit
 end 0

 pro $check,0
 lol 0
 lol 4
 rck 4
 lol 0
 bne *1
 loe seen
 lol 8
 bne *1
 ret 0
1
 loc 71
 cal $exit
 end 0

 exp $main
 pro $main,0
 loc 0
 sim
 lpi $handler
 sig
 asp 4

 loc WRONG_EXPECTATION
 lae small
 loc -2
 cal $check
 asp 12
 loc 0
 lae small
 loc 2
 cal $check
 asp 12
 loc 1
 lae small
 loc -3
 cal $check
 asp 12
 loc 2
 lae small
 loc 3
 cal $check
 asp 12

 loc 2
 lae minimum
 loc -2147483648
 cal $check
 asp 12
 loc 2
 lae minimum
 loc -2147483647
 cal $check
 asp 12
 loc 3
 lae minimum
 loc -2147483646
 cal $check
 asp 12
 loc 4
 lae minimum
 loc 2147483647
 cal $check
 asp 12

 loc 4
 lae maximum
 loc 2147483646
 cal $check
 asp 12
 loc 4
 lae maximum
 loc 2147483647
 cal $check
 asp 12
 loc 5
 lae maximum
 loc 2147483645
 cal $check
 asp 12
 loc 6
 lae maximum
 loc -2147483648
 cal $check
 asp 12

 loc 2
 sim
 loc 6
 lae small
 loc 2147483647
 cal $check
 asp 12
 loc 0
 ret 4
 end 0
