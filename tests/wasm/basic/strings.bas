10 A$ = "ACK" : B$ = " wasm"
20 C$ = A$ + B$
30 IF C$ = "ACK wasm" THEN GOSUB 100 ELSE PRINT "BASIC strings failed"
40 END
100 PRINT C$; " BASIC strings ok"
110 RETURN
