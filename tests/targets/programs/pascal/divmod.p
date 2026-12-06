program divmod(output);
procedure pair(x,y:integer);
begin writeln(x:1,'/',y:1,'=',(x div y):1,' ',(x mod y):1) end;
begin pair(-7,3); pair(7,3); pair(-1,3); pair(1,3) end.
