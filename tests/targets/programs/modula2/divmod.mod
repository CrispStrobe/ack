MODULE divmod;
FROM InOut IMPORT WriteInt, WriteString, WriteLn;
PROCEDURE pair(x, y: INTEGER);
BEGIN
  WriteInt(x, 1); WriteString('/'); WriteInt(y, 1); WriteString('=');
  WriteInt(x DIV y, 1); WriteString(' '); WriteInt(x, 1); WriteString('/');
  WriteInt(y, 1); WriteString('='); WriteInt(x MOD y, 1); WriteLn
END pair;
BEGIN
  pair(-7, 3); pair(7, -3); pair(-7, -3); pair(7, 3)
END divmod.
