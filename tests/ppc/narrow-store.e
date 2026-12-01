#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif
 mes 2,4,4

buffer
 bss 16,0,0

/* Deliberately keep the full word on the EM stack before STI 1/2.
 * A byte/halfword store must not make its source register equivalent to
 * the zero-extended value of the memory location. */
 pro $local,8
 lol 0
 lal -4
 sti 1
 lal -4
 loi 1
 lol 4
 bne *9
 lol 0
 lal -8
 sti 2
 lal -8
 loi 2
 lol 8
 bne *9
 ret 0
9
 loc 71
 cal $exit
 end 8

 pro $indirect,0
 lol 4
 lol 0
 sti 1
 lol 0
 loi 1
 lol 8
 bne *9
 lol 4
 lol 0
 adp 2
 sti 2
 lol 0
 adp 2
 loi 2
 lol 12
 bne *9
 ret 0
9
 loc 72
 cal $exit
 end 0

 pro $indexed,0
 lol 8
 lol 0
 lol 4
 ads 4
 sti 1
 lol 0
 lol 4
 ads 4
 loi 1
 lol 12
 bne *9
 lol 8
 lol 0
 lol 4
 ads 4
 sti 2
 lol 0
 lol 4
 ads 4
 loi 2
 lol 16
 bne *9
 ret 0
9
 loc 74
 cal $exit
 end 0

 pro $global_indexed,0
 lol 4
 lae buffer
 lol 0
 ads 4
 sti 1
 lae buffer
 lol 0
 ads 4
 loi 1
 lol 8
 bne *9
 lol 4
 lae buffer
 lol 0
 ads 4
 sti 2
 lae buffer
 lol 0
 ads 4
 loi 2
 lol 12
 bne *9
 ret 0
9
 loc 75
 cal $exit
 end 0

 pro $nested,0
 lol 4
 lxl 1
 adp -4
 sti 1
 lxl 1
 adp -4
 loi 1
 lol 8
 bne *9
 lol 4
 lxl 1
 adp -8
 sti 2
 lxl 1
 adp -8
 loi 2
 lol 12
 bne *9
 ret 0
9
 loc 73
 cal $exit
 end 0

 pro $check,8
 lol 8
 lol 4
 lol 0
 cal $local
 asp 12
 lol 8
 lol 4
 lol 0
 lae buffer
 cal $indirect
 asp 16
 lol 8
 lol 4
 lol 0
 loc 4
 lae buffer
 cal $indexed
 asp 20
 lol 8
 lol 4
 lol 0
 loc 8
 cal $global_indexed
 asp 16
 lol 8
 lol 4
 lol 0
 lor 0
 cal $nested
 asp 16
 ret 0
 end 8

 exp $main
 pro $main,0
 loc 0
 loc WRONG_EXPECTATION
 loc 0
 cal $check
 asp 12

 loc 255
 loc 255
 loc 255
 cal $check
 asp 12

 loc 256
 loc 0
 loc 256
 cal $check
 asp 12

 loc 19999
 loc 31
 loc 19999
 cal $check
 asp 12

 loc 65535
 loc 255
 loc -1
 cal $check
 asp 12

 loc 22136
 loc 120
 loc 305419896
 cal $check
 asp 12

 loc 0
 loc 0
 loc -2147483648
 cal $check
 asp 12

 loc 65535
 loc 255
 loc 2147483647
 cal $check
 asp 12
 loc 0
 ret 4
 end 0
