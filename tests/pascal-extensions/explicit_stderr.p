program diagnostics(output, stderr, datafile);
var datafile: text;
    value: integer;
begin
  reset(datafile);
  readln(datafile, value);
  writeln(stderr, 'warning ', value:1);
  writeln(output, 'value ', value:1)
end.
