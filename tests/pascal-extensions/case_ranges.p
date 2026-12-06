program case_ranges(output);
{ case label ranges lo..hi, else and otherwise parts }
type colour = (red, green, blue, cyan, magenta);
var i, n: integer; ch: char; c: colour;

function dense(i: integer): integer;
begin
  case i of
    0..3: dense := 1;
    4, 6: dense := 2;
    5: dense := 3;
    7..9, 11: dense := 4
  else
    dense := 0
  end
end;

function sparse(i: integer): integer;
begin
  { wide ranges: tested with comparisons, not expanded into a table }
  case i of
    -2147483647..-1000000: sparse := -2;
    -999999..-1: sparse := -1;
    0: sparse := 0;
    1..99999: sparse := 1;
    100000, 200000: sparse := 2;
    300000..2147483647: sparse := 3;
  otherwise
    sparse := 9
  end
end;

function classify(ch: char): integer;
begin
  case ch of
    'a'..'z': classify := 1;
    'A'..'Z': classify := 2;
    '0'..'9': classify := 3;
    else begin classify := 4 end;
  end
end;

begin
  for i := -1 to 12 do write(dense(i):1);
  writeln;
  write(sparse(-2147483647):3, sparse(-1000000):3, sparse(-999999):3, sparse(-1):3);
  write(sparse(0):3, sparse(1):3, sparse(99999):3, sparse(100000):3);
  write(sparse(150000):3, sparse(200000):3, sparse(299999):3, sparse(300000):3);
  writeln(sparse(maxint):3);
  write(classify('q'):1, classify('Q'):1, classify('7'):1, classify('#'):1);
  writeln;
  n := 0;
  for c := red to magenta do
    case c of
      red..blue: n := n + 1;
      cyan: n := n + 10;
    otherwise n := n + 100
    end;
  writeln(n:1);
  { a negative dense range }
  for i := -6 to 0 do
    case i of
      -5..-3: write('a');
      -2, -1: write('b');
      else write('c')
    end;
  writeln;
  { else part with several statements, no semicolon before else }
  ch := 'x';
  case ch of
    'a': writeln('no')
    else
      write('else1 ');
      writeln('else2')
  end
end.
