10 REM Nested DEF FN calls must preserve the enclosing function scope
20 REM and underscore identifiers must scan without hanging.
30 DEF FNA(X) = X + 1
40 DEF FNB(Y, Z) = FNA(Y) + Z * 10
50 IF FNB(5, 3) <> 36 THEN GOTO 9000
60 FOO_BAR = 7
70 IF FOO_BAR <> 7 THEN GOTO 9000
80 PRINT "ACK BASIC FN ok"
90 END
9000 PRINT "ACK BASIC FN failed"
9010 END
