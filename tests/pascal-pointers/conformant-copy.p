program pointercopies(output);
var first: array[-2..4] of integer;
    second: array[5..9] of integer;
    checks, sum, i: integer;

procedure copyvalues(values: array[lower..upper: integer] of integer);
var index: integer;

  procedure inspect;
  var j: integer;
  begin
    for j := lower to upper do
      if values[j] = j * 3 + 100 then checks := checks + 1
  end;

begin
  for index := lower to upper do
  begin
    sum := sum + values[index];
    values[index] := values[index] + 100
  end;
  inspect
end;

begin
  checks := 0;
  sum := 0;
  for i := -2 to 4 do first[i] := i * 3;
  for i := 5 to 9 do second[i] := i * 3;
  copyvalues(first);
  copyvalues(second);
  for i := -2 to 4 do
    if first[i] = i * 3 then checks := checks + 1;
  for i := 5 to 9 do
    if second[i] = i * 3 then checks := checks + 1;
  if (checks = 24) and (sum = 126) then
    writeln('Pascal conformant pointers passed')
  else
    writeln('Pascal conformant pointers rejected expectation')
end.
