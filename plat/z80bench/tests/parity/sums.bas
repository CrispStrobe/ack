10 REM Integer loop and output through the port-0 latch.
20 S% = 0
30 FOR I% = 1 TO 10
40 S% = S% + I% * I%
50 NEXT I%
60 PRINT "B"; S%
70 END
