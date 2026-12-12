MODULE temps;
FROM InOut IMPORT WriteInt, WriteLn;
PROCEDURE convert;
VAR c, total: INTEGER;
BEGIN
  total := 0;
  c := 0;
  REPEAT
    total := total + (c * 9) DIV 5 + 32;
    c := c + 1
  UNTIL c = 160;
  WriteInt(total, 1); WriteLn
END convert;
BEGIN convert END temps.
