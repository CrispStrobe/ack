program neg_case_overlap(output);
var i: integer;
begin
  i := 1;
  case i of
    1..5: writeln('a');
    5..9: writeln('b')
  end
end.
