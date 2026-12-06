program arrays(output);
type vec=array[1..8] of integer; grid=array[1..3,1..4] of integer;
var row:vec; g:grid; i,j,s:integer;
begin for i:=1 to 8 do row[i]:=i*i;
 s:=0; for i:=1 to 8 do s:=s+row[i]; writeln(s:1);
 for i:=1 to 3 do for j:=1 to 4 do g[i,j]:=i*10+j;
 s:=0; for i:=1 to 3 do for j:=1 to 4 do s:=s+g[i,j];
 writeln(s:1, ' ', g[3,4]:1, ' ', g[1,2]:1)
end.
