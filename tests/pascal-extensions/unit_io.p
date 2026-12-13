program unit_io(input, output);
uses SharedIO;
var x: integer;
begin
  readln(stdin, x);
  writeln(output, 'program ', x:1);
  ShowNext;
  readln(input, x);
  writeln(stdout, 'program ', x:1)
end.
