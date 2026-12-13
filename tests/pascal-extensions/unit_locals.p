program unit_locals;
{ Interface headings supply the parameters of Bump and Sum.
  Add needs a static link to Bump, while Show needs none. }
uses LocUnit;
var n: integer;
begin
  Show;
  n := 30;
  Bump(n, 3);
  writeln(Sum(n, 9):1)
end.
