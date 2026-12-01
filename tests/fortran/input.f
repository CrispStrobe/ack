      PROGRAM INPUTTEST
      INTEGER I, J, IOS
      READ(*,'(2I6)',IOSTAT=IOS) I,J
      IF(IOS.NE.0.OR.I.NE.21.OR.J.NE.3) STOP 1
      WRITE(*,'(A,I4)') 'Fortran input sum=',I+J
      END
