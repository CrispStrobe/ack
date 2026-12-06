program p(output);
function twice(x:integer):integer; begin twice:=2*x end;
function apply(function f(x:integer):integer; v:integer):integer; begin apply:=f(v) end;
begin writeln(apply(twice,21))
end.
