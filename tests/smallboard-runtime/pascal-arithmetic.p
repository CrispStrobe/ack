program arithmetic;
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
  assert((sum = 91) and (product = 720))
end.
