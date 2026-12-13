unit LocUnit;
interface
procedure Show;
procedure Bump(var n: integer; delta: integer);
function Sum(a, b: integer): integer;
implementation
procedure Show;
var n: integer;
begin
  n := 5;
  Bump(n, 7);
  writeln(n:1)
end;
procedure Bump;
var t: integer;
  procedure Add;
  begin
    n := n + t
  end;
begin
  t := delta;
  Add
end;
function Sum;
var t: integer;
begin
  t := a + b;
  Sum := t
end;
end.
