program mul(output);
procedure test;
var i, sum: integer;
begin
  sum := 0;
  i := 0;
  repeat
    sum := sum + 7 * (i + 3);
    i := i + 1
  until i = 4;
  writeln(sum:1)
end;
begin test end.
