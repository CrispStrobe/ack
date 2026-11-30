#
#ifndef LOWER
#define LOWER 1
#endif
#ifndef RANGE
#define RANGE 2
#endif
#ifndef INDEX
#define INDEX (LOWER+RANGE)
#endif
#ifndef ARRAY_OP
#define ARRAY_OP 0
#endif
#ifndef EXPECT_OFFSET
#define EXPECT_OFFSET (INDEX-LOWER)
#endif
#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

 mes 2,EM_WSIZE,EM_PSIZE
values
 bss 3*EM_WSIZE,0,1
descriptor
 con LOWER,RANGE,EM_WSIZE

 exp $main
 pro $main,0
 loc 0
 sim
#if ARRAY_OP == 0 || ARRAY_OP == 1
 loc 42
 lae values
 loc INDEX
 lae descriptor
 sar EM_WSIZE
#endif
#if ARRAY_OP == 0 || ARRAY_OP == 2
 lae values
 loc INDEX
 lae descriptor
 lar EM_WSIZE
#if ARRAY_OP == 0
 loc 42+WRONG_EXPECTATION
 bne *9
#else
 asp EM_WSIZE
#endif
#endif
#if ARRAY_OP == 0 || ARRAY_OP == 3
 lae values
 loc INDEX
 lae descriptor
 aar EM_WSIZE
 lae values
 adp EXPECT_OFFSET*EM_WSIZE
 cmp
 zne *9
#endif
 loc 0
 ret EM_WSIZE
9
 loc 71
 ret EM_WSIZE
 end 0
