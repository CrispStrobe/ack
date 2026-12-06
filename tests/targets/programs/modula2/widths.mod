MODULE widths;
FROM InOut IMPORT WriteString, WriteInt, WriteLn;
BEGIN
  WriteInt(-42, 1); WriteString(' '); WriteInt(42, 1); WriteString(' ');
  WriteInt(-7, 1); WriteLn;
  WriteString('['); WriteInt(42, 5); WriteString(']['); WriteInt(-42, 5);
  WriteString(']['); WriteInt(-7, 4); WriteString(']'); WriteLn;
  WriteString('['); WriteInt(-12345, 6); WriteString(']['); WriteInt(7, 1);
  WriteString(']'); WriteLn;
  WriteInt(-32767, 1); WriteLn
END widths.
