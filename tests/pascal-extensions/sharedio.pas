unit SharedIO;
interface
procedure ShowNext;
implementation
var value: integer;
procedure ShowNext;
begin
  readln(input, value);
  writeln(stdout, 'unit ', value:1);
  readln(stdin, value);
  writeln(output, 'unit ', value:1)
end;
initialization
  writeln('init')
finalization
  writeln('done')
end.
