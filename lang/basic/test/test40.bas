10 REM Large DATA tables (>256 bytes) must compile on pdpv7/cg and READ/RESTORE cleanly.
20 DATA "alpha-01","bravo-02","charlie-03","delta-04","echo-05","foxtrot-06"
30 DATA "golf-07","hotel-08","india-09","juliet-10","kilo-11","lima-12"
40 DATA "mike-13","november-14","oscar-15","papa-16","quebec-17","romeo-18"
50 DATA "sierra-19","tango-20","uniform-21","victor-22","whiskey-23","xray-24"
60 DATA "yankee-25","zulu-26","omega-27","final-28","sentinel-29","last-30"
70 FOR I% = 1 TO 30
80 READ S$
90 IF I% = 1 AND S$ <> "alpha-01" THEN GOTO 9000
100 IF I% = 15 AND S$ <> "oscar-15" THEN GOTO 9000
110 IF I% = 30 AND S$ <> "last-30" THEN GOTO 9000
120 NEXT I%
130 RESTORE 40
140 READ S$
150 IF S$ <> "mike-13" THEN GOTO 9000
160 PRINT "ACK BASIC large DATA ok"
170 END
9000 PRINT "ACK BASIC large DATA failed"
9010 END
