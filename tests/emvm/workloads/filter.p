program filter(output);
procedure smooth;
var i, a, b, c, total: integer;
begin
  a := 0;
  b := 0;
  total := 0;
  for i := 0 to 511 do
  begin
    c := i mod 37;
    total := total + (a * 3 + b * 10 + c * 3) div 16;
    a := b;
    b := c
  end;
  writeln(total:1)
end;
begin smooth end.
