program p(output);
var a:array[1..4] of integer; i:integer;
function sum(var v:array[lo..hi:integer] of integer):integer; var i,t:integer; begin t:=0; for i:=lo to hi do t:=t+v[i]; sum:=t end;
begin for i:=1 to 4 do a[i]:=i; writeln(sum(a))
end.
