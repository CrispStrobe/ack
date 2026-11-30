program sets(output);
type smallset = set of 0..15;
var selected: smallset; i, total: integer;
begin
  selected := [1, 3, 5, 7] + [2, 4, 6] - [3];
  total := 0;
  for i := 0 to 15 do
    if i in selected then total := total + i;
  if (total = 25) and not (3 in selected) then
    writeln('Pascal sets and .pas ok')
  else writeln('Pascal sets failed')
end.
