program strictbuiltins;
var s: string;
    i: integer;
    b: byte;
begin
  randomize;
  b := random(10);
  i := sizeof(integer) + paramcount;
  s := inttostr(i) + copy('abc', 1, 2);
  i := upcase('a');
  writeln(s, b, i)
end.
