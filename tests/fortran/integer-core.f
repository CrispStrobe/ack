      PROGRAM INTEGERCORE
      INTEGER I, S, A(4), P, E
      INTEGER*2 H
      DATA A /3,5,7,9/
      S=0
      DO 10 I=1,4
      S=S+A(I)*I
   10 CONTINUE
      IF(S.NE.70) STOP 1
      I=32767
      I=I+1
      IF(I.NE.32768) STOP 2
      H=-12345
      I=H
      IF(I.NE.-12345) STOP 3
      P=3
      E=5
      I=P**E
      IF(I.NE.243) STOP 4
      E=-2
      I=P**E
      IF(I.NE.0) STOP 5
      P=-1
      E=-3
      I=P**E
      IF(I.NE.-1) STOP 6
      END
