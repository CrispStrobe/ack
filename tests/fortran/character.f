      PROGRAM CHARACTERIO
      CHARACTER*12 TEXT
      CHARACTER*24 RECORD
      INTEGER I, IOS
      TEXT='hello'//' world'
      IF(TEXT.NE.'hello world') STOP 1
      TEXT(7:11)='there'
      IF(TEXT.NE.'hello there') STOP 2
      WRITE(RECORD,'(I6,1X,A12)') 12345,TEXT
      TEXT=' '
      READ(RECORD,'(I6,1X,A12)',IOSTAT=IOS) I,TEXT
      IF(IOS.NE.0.OR.I.NE.12345.OR.TEXT.NE.'hello there') STOP 3
      WRITE(*,'(A)') 'Fortran character and internal IO passed'
      END
