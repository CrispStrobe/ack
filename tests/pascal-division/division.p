program division(output);
var x, y, n: integer; a, b, expected: long;
begin
  x := -404; y := 2;
  assert(x div y = -202);
  assert(x mod y = 0);
  x := -7; y := 3;
  assert(x div y = -2);
  assert(x mod y = 2);
  y := -3;
  assert(x div y = 2);
  x := 7;
  assert(x div y = -2);
  x := -maxint; x := x - 1; y := 1;
  assert(x div y = x);
  a := -1;
  for n := 1 to 31 do a := a * 2;
  b := 1;
  assert(a div b = a);
  expected := -7158;
  expected := expected * 10000 - 2788;
  expected := expected * 10 - 2;
  b := 3;
  assert(a div b = expected);
  assert(a mod b = 1);
  b := -3;
  assert(a div b = -expected);
  writeln('Pascal division: passed')
end.
