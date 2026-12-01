      PROGRAM LISTINPUT
      INTEGER I, J, IOS
      READ(*,*,IOSTAT=IOS) I,J
      IF(IOS.NE.0.OR.I.NE.21.OR.J.NE.3) STOP 1
      WRITE(*,'(A,I4)') 'Fortran list input sum=',I+J
      END
