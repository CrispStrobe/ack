MODULE fib;
FROM InOut IMPORT WriteInt, WriteLn;
VAR a, b, t, i: INTEGER;
BEGIN
  a := 0; b := 1;
  FOR i := 1 TO 15 DO
    WriteInt(a, 1); WriteLn;
    t := a + b; a := b; b := t
  END
END fib.
