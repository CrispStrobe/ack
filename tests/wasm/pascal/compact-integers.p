program arithmetic(output);
var i, sum, product: integer;
function square(x: integer): integer;
begin square := x * x end;
procedure accumulate(var value: integer; x: integer);
begin value := value + square(x) end;
begin
  sum := 0; product := 1;
  for i := 1 to 6 do begin
    accumulate(sum, i); product := product * i
  end;
  if (sum = 91) and (product = 720) then
    writeln('Pascal arithmetic ok')
  else writeln('Pascal arithmetic failed')
end.
