      PROGRAM FORMATGROWTH
      CHARACTER*400 FMT
      CHARACTER*160 RECORD
      INTEGER I, J, IOS
      WRITE(RECORD,'(I3)') 37
      READ(RECORD,'(I3)') J
      IF(J.NE.37) STOP 1
      FMT='('
      DO 10 I=1,130
      FMT(2*I:2*I+1)='X,'
 10   CONTINUE
      FMT(262:265)='I3)'
      WRITE(RECORD,FMT,IOSTAT=IOS) 123
      IF(IOS.NE.0.OR.RECORD(131:133).NE.'123') STOP 2
      READ(RECORD,FMT,IOSTAT=IOS) J
      IF(IOS.NE.0.OR.J.NE.123) STOP 3
      WRITE(RECORD,'(I3)') -45
      IF(RECORD(1:3).NE.'-45') STOP 4
      WRITE(RECORD,'(7X,''q'',I2)') 12
      IF(RECORD(8:10).NE.'q12') STOP 5
      WRITE(RECORD,'(15X,3Habc,I2)') 12
      IF(RECORD(16:20).NE.'abc12') STOP 6
      WRITE(*,'(A)') 'Fortran format growth passed'
      END
