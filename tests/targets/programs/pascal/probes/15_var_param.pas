program p(output);
var a,b:integer;
procedure swap(var x,y:integer); var t:integer; begin t:=x; x:=y; y:=t end;
begin a:=1; b:=2; swap(a,b); writeln(a,' ',b)
end.
