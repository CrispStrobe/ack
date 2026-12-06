MODULE cases;
FROM InOut IMPORT WriteInt, WriteLn;
VAR i: INTEGER;
PROCEDURE classify(n: INTEGER): INTEGER;
BEGIN
  CASE n OF
    0: RETURN 10 |
    1: RETURN 11 |
    2, 3: RETURN 12
  ELSE
    RETURN 99
  END
END classify;
BEGIN
  FOR i := 0 TO 5 DO WriteInt(classify(i), 1); WriteLn END
END cases.
