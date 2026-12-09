program units;
{ Wave 13: user units -- interface import with "uses", nested unit
  dependencies (W13UA uses W13UB), the three unit body forms, and
  initialization / finalization order. }
uses W13UA, W13UB, W13UC;
var c: W13UB.TColor;
begin
  for c := Red to Blue do
    writeln(Describe(c));
  writeln(Greeting, ' ', ColorName(Green), ' ', BCount);
  { unit-qualified names }
  c := W13UB.Blue;
  W13UB.BCount := 42;
  writeln(W13UA.Describe(c), ' ', W13UC.Greeting)
end.
