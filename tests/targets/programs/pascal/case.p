program cases(output);
var i:integer;
function classify(n:integer):integer;
begin case n of
  0: classify:=10;
  1: classify:=11;
  2,3: classify:=12;
  4,5: classify:=99
 end
end;
begin for i:=0 to 5 do writeln(classify(i):1) end.
