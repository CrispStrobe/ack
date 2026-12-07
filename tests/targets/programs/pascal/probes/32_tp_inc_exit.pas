program p;
var i:integer;
procedure q; begin inc(i,40); exit; i:=0 end;
begin i:=1; inc(i); q; writeln(i)
end.
