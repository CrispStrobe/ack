program p(output);
type pt=record x,y:integer end;
var a:pt;
begin with a do begin x:=6; y:=7 end; writeln(a.x*a.y)
end.
