MODULE mul;
FROM InOut IMPORT WriteInt, WriteLn;
PROCEDURE test;
VAR i, sum: INTEGER;
BEGIN
  sum := 0;
  i := 0;
  REPEAT
    sum := sum + 7 * (i + 3);
    i := i + 1
  UNTIL i = 4;
  WriteInt(sum, 1); WriteLn
END test;
BEGIN test END mul.
