program inc_range(output);
{ inc keeps the range check of the variable's type }
var s: 1..10;
begin
  s := 10;
  inc(s);
  writeln('not reached')
end.
