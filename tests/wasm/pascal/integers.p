program integers(output);
var i, sum, factorial: integer;
function square(x: integer): integer;
begin
  square := x * x
end;
procedure accumulate(var value: integer; limit: integer);
var n: integer;
  function term(x: integer): integer;
  begin
    term := square(x) + limit
  end;
begin
  for n := 1 to limit do value := value + term(n)
end;
begin
  sum := 0;
  accumulate(sum, 6);
  factorial := 1;
  for i := 1 to 6 do factorial := factorial * i;
  writeln('Pascal sum=', sum:1, ' factorial=', factorial:1)
end.
