program unit_shadow;
{ Wave 13: a program's own declarations hide names a unit exports (FPC);
  the unit's other names stay visible, and the unit qualifier still
  reaches the hidden one }
uses W13US;
const Limit = 3;
function Twice(n: integer): integer;
begin
  Twice := n + n + 1000
end;
var i: integer;
begin
  for i := 1 to Limit do
    writeln(i, ' ', Twice(i), ' ', W13US.Twice(i), ' ', Square(i));
  writeln('unit limit ', W13US.Limit, ', unit calls ', Calls)
end.
