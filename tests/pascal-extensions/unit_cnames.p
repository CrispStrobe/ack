program unit_cnames(output);
{ A unit may export the name of a C routine: the program gets the unit's
  routine, and the runtime (new) keeps the C one. }
uses CNames;
var p: ^integer; n: integer;
begin
  new(p);
  p^ := 5;
  n := 20;
  malloc(n);
  writeln(getenv(20):1, ' ', strlen(p^):1, ' ', n:1);
  dispose(p)
end.
