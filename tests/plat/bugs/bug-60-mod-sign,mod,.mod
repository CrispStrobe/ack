MODULE test;
FROM Test IMPORT fail, finished;

(* ACK Modula-2 follows PIM4 rounding (toward negative infinity): constants
 * and runtime must agree. See issue #60. *)

CONST
  a = 31;
  b = -10;
  c = -31;
  d = 10;

VAR
  x, y: INTEGER;

BEGIN
  IF (a DIV d) # 3 THEN fail(1); END;
  IF (a MOD d) # 1 THEN fail(2); END;
  IF (a DIV b) # -4 THEN fail(3); END;
  IF (a MOD b) # -9 THEN fail(4); END;
  IF (c DIV d) # -4 THEN fail(5); END;
  IF (c MOD d) # 9 THEN fail(6); END;
  IF (c DIV b) # 3 THEN fail(7); END;
  IF (c MOD b) # -1 THEN fail(8); END;

  x := 31;
  y := -10;
  IF (x DIV y) # -4 THEN fail(9); END;
  IF (x MOD y) # -9 THEN fail(10); END;
  x := -31;
  y := 10;
  IF (x DIV y) # -4 THEN fail(11); END;
  IF (x MOD y) # 9 THEN fail(12); END;
  x := -31;
  y := -10;
  IF (x DIV y) # 3 THEN fail(13); END;
  IF (x MOD y) # -1 THEN fail(14); END;

  finished;
END test.
