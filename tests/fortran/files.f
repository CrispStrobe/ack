      PROGRAM FILETEST
      INTEGER I, J, IOS
      LOGICAL PRESENT
      OPEN(UNIT=12,FILE='state.dat',STATUS='NEW',IOSTAT=IOS)
      IF(IOS.NE.0) STOP 1
      WRITE(12,'(I6)') 12345
      WRITE(12,'(I6)') -2345
      REWIND(12)
      READ(12,'(I6)') I
      READ(12,'(I6)') J
      IF(I+J.NE.10000) STOP 2
      CLOSE(12,STATUS='KEEP')
      INQUIRE(FILE='state.dat',EXIST=PRESENT)
      IF(.NOT.PRESENT) STOP 3
      OPEN(UNIT=12,FILE='state.dat',STATUS='NEW',IOSTAT=IOS)
      IF(IOS.EQ.0) STOP 4
      OPEN(UNIT=12,FILE='state.dat',STATUS='OLD',IOSTAT=IOS)
      IF(IOS.NE.0) STOP 5
      READ(12,'(I6)') I
      IF(I.NE.12345) STOP 6
      CLOSE(12,STATUS='DELETE',IOSTAT=IOS)
      IF(IOS.NE.0) STOP 7
      INQUIRE(FILE='state.dat',EXIST=PRESENT)
      IF(PRESENT) STOP 8
      OPEN(UNIT=13,STATUS='SCRATCH',IOSTAT=IOS)
      IF(IOS.NE.0) STOP 9
      WRITE(13,'(A)') 'scratch record'
      CLOSE(13)
      WRITE(*,'(A)') 'Fortran files passed'
      END
