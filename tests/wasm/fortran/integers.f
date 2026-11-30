      PROGRAM INTEGERS
      INTEGER I, S, P, A(6), SQUARE
      DATA A /1,2,3,4,5,6/
      S=0
      P=1
      DO 10 I=1,6
      S=S+SQUARE(A(I))
      P=P*I
   10 CONTINUE
      IF(S.NE.91.OR.P.NE.720) STOP 1
      WRITE(*,'(A,I4,A,I4)') 'Fortran sum=',S,' product=',P
      END
      INTEGER FUNCTION SQUARE(N)
      INTEGER N
      SQUARE=N*N
      RETURN
      END
