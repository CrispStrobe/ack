program p(output);
type color=(red,green,blue);
var c:color;
begin c:=green; writeln(ord(c), ' ', ord(succ(c)), ' ', ord(pred(c)));
 for c:=red to blue do write(ord(c):1); writeln
end.
