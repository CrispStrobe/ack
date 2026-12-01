program pointerjumps(output);
label 900;
var checks, total, sentinel: integer;

procedure frame(seed: integer);
label 100;
var local: array[-3..10] of integer;
    i: integer;

  procedure escape(depth: integer);
  var scratch: array[1..17] of integer;
      j: integer;
  begin
    for j := 1 to 17 do scratch[j] := depth * 20 + j;
    total := total + scratch[17];
    if depth > 0 then escape(depth - 1) else goto 100;
    checks := -1000
  end;

  procedure leave;
  begin
    goto 900
  end;

  function afterjump(value: integer): integer;
  var a, b, c: integer;
  begin
    a := value + 2;
    b := a * 3;
    c := b - 5;
    afterjump := c
  end;

begin
  for i := -3 to 10 do local[i] := seed + i;
  escape(3);
  checks := -2000;
100:
  for i := -3 to 10 do
    if local[i] = seed + i then checks := checks + 1;
  sentinel := afterjump(local[10]);
  leave;
  checks := -3000
end;

begin
  checks := 0;
  total := 0;
  sentinel := 0;
  frame(11);
  checks := -4000;
900:
  if (checks = 14) and (total = 188) and (sentinel = 64) then
    writeln('Pascal nonlocal pointers passed')
  else
    writeln('Pascal nonlocal pointers rejected expectation')
end.
