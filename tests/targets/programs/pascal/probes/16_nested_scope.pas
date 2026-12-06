program p(output);
procedure outer; var k:integer;
 procedure inner; begin k:=k*6 end;
begin k:=7; inner; writeln(k) end;
begin outer
end.
