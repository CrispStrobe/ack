unit W13US;
interface
const Limit = 10;
var Calls: integer;
function Twice(n: integer): integer;
function Square(n: integer): integer;
implementation
function Twice(n: integer): integer;
begin
  Calls := Calls + 1;
  Twice := 2 * n
end;
function Square(n: integer): integer;
begin
  Calls := Calls + 1;
  Square := n * n
end;
initialization
  Calls := 0
end.
