program include;
(* The include directive ($I name): Turbo51's examples take function
   bodies and table data from include files; the name's case and the
   spaces around it do not matter *)
const
  Table: array [0..5] of Byte = ({$I include_tab.inc });

function Upcase2(Ch: Char): Char;
{$I INCLUDE_BODY.inc }

var
  i, s: Integer;
begin
  s := 0;
  for i := 0 to 5 do
    s := s + Table[i];
  writeln('table ', Table[0], ' ', Table[5], ' sum ', s);
  writeln('body ', Upcase2('q'), Upcase2('x'));
  writeln('line ', 'after the includes')
end.
