MODULE main;
FROM InOut IMPORT WriteString, WriteInt, WriteLn;
FROM Values IMPORT TwicePlusOne;
BEGIN
  WriteString('Modula-2 modules=');
  WriteInt(TwicePlusOne(11), 1); WriteLn
END main.
