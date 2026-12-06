program p(output);
type pn=^node; node=record v:integer; next:pn end;
var h,q:pn; i,t:integer;
begin h:=nil; for i:=1 to 4 do begin new(q); q^.v:=i; q^.next:=h; h:=q end;
 t:=0; while h<>nil do begin t:=t*10+h^.v; q:=h; h:=h^.next; dispose(q) end; writeln(t)
end.
