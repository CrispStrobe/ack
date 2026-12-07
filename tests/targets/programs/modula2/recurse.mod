MODULE recurse;
FROM InOut IMPORT WriteInt, WriteString, WriteLn;
VAR seen: INTEGER;
PROCEDURE total(n: INTEGER): INTEGER;
BEGIN
  IF n = 0 THEN RETURN 0 END;
  seen := seen + 1;
  RETURN n + total(n - 1)
END total;
BEGIN
  seen := 0;
  WriteInt(total(60), 1); WriteString(' '); WriteInt(seen + 1, 1); WriteLn
END recurse.
