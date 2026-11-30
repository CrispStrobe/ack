MODULE integers;
FROM InOut IMPORT WriteString, WriteInt, WriteLn;
VAR i, sum: INTEGER;
PROCEDURE Factorial(n: INTEGER): INTEGER;
BEGIN
  IF n = 0 THEN RETURN 1 END;
  RETURN n * Factorial(n - 1)
END Factorial;
PROCEDURE AddSquares(VAR value: INTEGER; limit: INTEGER);
VAR n: INTEGER;
  PROCEDURE Term(x: INTEGER): INTEGER;
  BEGIN
    RETURN x * x + limit
  END Term;
BEGIN
  FOR n := 1 TO limit DO value := value + Term(n) END
END AddSquares;
BEGIN
  sum := 0; AddSquares(sum, 6);
  WriteString('Modula-2 sum='); WriteInt(sum, 1);
  WriteString(' factorial='); WriteInt(Factorial(6), 1); WriteLn
END integers.
