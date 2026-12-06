program p(output);
var f:file of integer; i,t,v:integer;
begin rewrite(f); for i:=1 to 3 do write(f,i*i); reset(f); t:=0; while not eof(f) do begin read(f,v); t:=t+v end; writeln(t)
end.
