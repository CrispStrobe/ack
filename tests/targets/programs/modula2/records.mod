MODULE records;
FROM InOut IMPORT WriteInt, WriteString, WriteLn;
TYPE point = RECORD x, y: INTEGER END;
VAR path: ARRAY[1..4] OF point;
    origin: point; i, s: INTEGER;
BEGIN
  origin.x := 1; origin.y := 2;
  FOR i := 1 TO 4 DO path[i].x := i; path[i].y := i * i END;
  s := origin.x + origin.y;
  FOR i := 1 TO 4 DO s := s + path[i].x + path[i].y END;
  WriteInt(s, 1); WriteString(' '); WriteInt(path[4].y, 1); WriteLn
END records.
