MODULE sums;
(* Integer loop, procedure call and output through the port-0 latch. *)
FROM InOut IMPORT Write, WriteInt, WriteLn;
VAR i, s: INTEGER;
PROCEDURE Sq(x: INTEGER): INTEGER;
BEGIN
  RETURN x * x
END Sq;
BEGIN
  s := 0;
  FOR i := 1 TO 10 DO
    s := s + Sq(i)
  END;
  Write("M"); WriteInt(s, 1); WriteLn
END sums.
