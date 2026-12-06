program p(output);
function fact(n:integer):integer; begin if n<=1 then fact:=1 else fact:=n*fact(n-1) end;
begin writeln(fact(7))
end.
