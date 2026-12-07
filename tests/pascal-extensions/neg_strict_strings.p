program strictstrings;
var s: string;
    n: integer;
begin
  s := 'ab';
  n := length(s) + high(s);
  if 'CAT' < 'HOUND' then n := 0;
  writeln(n)
end.
