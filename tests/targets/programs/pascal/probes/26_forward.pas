program p(output);
function odd2(n:integer):boolean; forward;
function even2(n:integer):boolean; begin if n=0 then even2:=true else even2:=odd2(n-1) end;
function odd2; begin if n=0 then odd2:=false else odd2:=even2(n-1) end;
begin if even2(10) then writeln('even') else writeln('odd')
end.
