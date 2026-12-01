program arrays;
var values: array[1..5] of integer;
    i, sum: integer;
begin
  for i := 1 to 5 do values[i] := i * i;
  sum := 0;
  for i := 5 downto 1 do sum := sum + values[i];
  assert(sum = 55)
end.
