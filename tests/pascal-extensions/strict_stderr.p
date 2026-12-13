program ordinaryfile(output, stderr);
var stderr: text;
    value: integer;
begin
  reset(stderr);
  readln(stderr, value);
  writeln(output, 'value ', value:1)
end.
