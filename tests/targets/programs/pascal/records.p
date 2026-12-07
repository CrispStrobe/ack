program records(output);
type point=record x,y:integer end;
var path:array[1..4] of point; origin:point; i,s:integer;
begin origin.x:=1; origin.y:=2;
 for i:=1 to 4 do begin path[i].x:=i; path[i].y:=i*i end;
 s:=origin.x+origin.y;
 for i:=1 to 4 do s:=s+path[i].x+path[i].y;
 writeln(s:1, ' ', path[4].y:1)
end.
