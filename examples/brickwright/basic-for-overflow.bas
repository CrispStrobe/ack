10 REM Bounded diagnostic only: the 16-bit targets wrap integer addition.
20 REM This records an existing limitation, not the documented overflow trap.
30 N% = 0
40 FOR I% = 32767 TO 32767
50 N% = N% + 1
60 IF N% = 2 THEN GOTO 90
70 NEXT I%
80 GOTO 9000
90 IF I% <> -32767 - 1 THEN GOTO 9000
100 N% = 0
110 FOR I% = -32767 - 1 TO -32767 - 1 STEP -1
120 N% = N% + 1
130 IF N% = 2 THEN GOTO 160
140 NEXT I%
150 GOTO 9000
160 IF I% <> 32767 THEN GOTO 9000
170 PRINT "ACK integer FOR overflow wraps"
180 END
9000 PRINT "ACK integer FOR overflow changed"
9010 END
