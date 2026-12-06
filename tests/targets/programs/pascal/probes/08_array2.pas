program p(output);
var m:array[1..3,1..3] of integer; i,j,t:integer;
begin t:=0; for i:=1 to 3 do for j:=1 to 3 do m[i,j]:=i*j; for i:=1 to 3 do t:=t+m[i][i]; writeln(t)
end.
