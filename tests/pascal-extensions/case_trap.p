program case_trap(output);
{ without else/otherwise an unmatched selector still traps }
var i: integer;
begin
  i := 5;
  case i of
    1..3: writeln('low');
    10..20: writeln('high')
  end;
  writeln('not reached')
end.
