MODULE arrays;
FROM InOut IMPORT WriteInt, WriteString, WriteLn;
VAR row: ARRAY[1..8] OF INTEGER;
    grid: ARRAY[1..3], [1..4] OF INTEGER;
    i, j, s: INTEGER;
BEGIN
  FOR i := 1 TO 8 DO row[i] := i * i END;
  s := 0; FOR i := 1 TO 8 DO s := s + row[i] END;
  WriteInt(s, 1); WriteLn;
  FOR i := 1 TO 3 DO FOR j := 1 TO 4 DO grid[i, j] := i * 10 + j END END;
  s := 0; FOR i := 1 TO 3 DO FOR j := 1 TO 4 DO s := s + grid[i, j] END END;
  WriteInt(s, 1); WriteString(' '); WriteInt(grid[3, 4], 1);
  WriteString(' '); WriteInt(grid[1, 2], 1); WriteLn
END arrays.
