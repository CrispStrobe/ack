program negstrictisodeviance(output);
label 10;
type
  t1 = integer;
  r1 = record
    a: t1;
    t1: char;
  end;
var
  x: integer;
  s: set of 1..3;
  b: boolean;
procedure p(a: integer; b: integer);
begin
end;
procedure q(procedure f(a, b: integer));
begin
  f(1, 2);
end;
begin
  x := 10div 2;
  b := s in [];
  b := '12' in [];
  q(p);
end.
