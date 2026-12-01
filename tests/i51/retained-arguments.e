#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif
 mes 2,2,2
 exp $_m_a_i_n
 pro $_m_a_i_n,0
 /* Leave the second argument on the stack for the next call. The ASP
  * removes only the first argument, not every argument the callee uses. */
 loc 4660
 loc 7
 cal $retained_arg
 asp 2
 lfr 2
#if WRONG_EXPECTATION
 loc 4668
#else
 loc 4667
#endif
 bne *9
 loc 9
 cal $retained_arg
 asp 2
 lfr 2
 loc 4669
 bne *9
 /* Both the reused argument and the caller's stack remain intact. */
 loc 4660
 bne *9
 loc 0
 cal $_exit
9
 loc 91
 cal $_exit
 end 0
