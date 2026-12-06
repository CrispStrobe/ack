program p(output);
var i,t:integer;
begin t:=0; for i:=10 downto 1 do t:=t+i; i:=0; repeat i:=i+1 until i=3; while i<9 do i:=i*3; writeln(t,' ',i)
end.
