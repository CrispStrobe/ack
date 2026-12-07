program p(output);
var a:array[1..5] of integer; i,t:integer;
begin t:=0; for i:=1 to 5 do a[i]:=i*i; for i:=1 to 5 do t:=t+a[i]; writeln(t)
end.
