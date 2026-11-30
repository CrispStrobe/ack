10 REM All variables and FOR bounds use integer expressions on CP/M.
20 Z% = 0 : O% = 1 : N% = 6
30 S% = Z% : F% = O%
40 FOR I% = O% TO N% STEP O%
50 S% = S% + I% * I%
60 F% = F% * I%
70 NEXT I%
80 IF S% = 91 AND F% = 720 THEN 100
90 PRINT "BASIC integers failed" : END
100 GOSUB 200
110 END
200 PRINT "BASIC sum="; S%; "factorial="; F%
210 RETURN
