      PROGRAM INTEGERARRAYS
      INTEGER A(4), I, S, F, N
      DATA A /3,5,7,9/
      S=0
      DO 10 I=1,4
      S=S+A(I)*A(5-I)
   10 CONTINUE
      IF(S.NE.124) STOP 1
      F=1
      N=6
   20 IF(N.LE.1) GOTO 30
      F=F*N
      N=N-1
      GOTO 20
   30 IF(F.NE.720) STOP 2
      IF(MOD(F,7).NE.6) STOP 3
      END
