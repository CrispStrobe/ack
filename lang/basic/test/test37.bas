10 REM Floating FOR control and integer coercions retain their old paths.
20 S% = 0
30 FOR D# = 1.5 TO 3.5 STEP 0.5
40 S% = S% + 1
50 NEXT D#
60 IF S% <> 5 THEN GOTO 9000
70 IF D# <> 4.0 THEN GOTO 9000
80 S% = 0
90 FOR F! = 3.5 TO 1.5 STEP -0.5
100 S% = S% + 1
110 NEXT F!
120 IF S% <> 5 THEN GOTO 9000
130 IF F! <> 1.0 THEN GOTO 9000
140 REM Conversion to integer still rounds each FOR expression.
150 S% = 0
160 FOR I% = 1.4 TO 3.4 STEP 1.4
170 S% = S% + I%
180 NEXT I%
190 IF S% <> 6 THEN GOTO 9000
200 IF I% <> 4 THEN GOTO 9000
210 S% = 0
220 FOR I% = -1.4 TO -3.4 STEP -1.4
230 S% = S% + I%
240 NEXT I%
250 IF S% <> -6 THEN GOTO 9000
260 IF I% <> -4 THEN GOTO 9000
270 PRINT "ACK floating FOR ok"
280 END
9000 PRINT "ACK floating FOR failed"
9010 END
