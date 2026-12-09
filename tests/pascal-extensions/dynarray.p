program dynarray_test(output);

type
    TIntArr = array of integer;
    TGrid = array of array of integer;
    TPair = record
        a, b: integer;
    end;
    TStatic3 = array[10..12] of integer;

function make_pair(x, y: integer): TPair;
var
    p: TPair;
begin
    p.a := x;
    p.b := y;
    make_pair := p;
end;

function sum_open(a: array of integer): integer;
var
    i, s: integer;
begin
    s := 0;
    for i := low(a) to high(a) do
        s := s + a[i];
    sum_open := s;
end;

function bump_global(var g: integer): integer;
begin
    g := g + 5;
    bump_global := g;
end;

var
    a: TIntArr;
    g: TGrid;
    st: TStatic3;
    p: TPair;
    buf1, buf2: packed array[0..7] of byte;
    i, j, tot, gv: integer;
    s: string;
begin
    { Empty dynamic array }
    writeln('empty ', length(a):0, ' ', high(a):0, ' ', low(a):0);

    { 1D dynamic array allocate, fill, resize }
    setlength(a, 4);
    for i := 0 to high(a) do
        a[i] := (i + 1) * 10;
    writeln('1d ', length(a):0, ' ', high(a):0, ' ', sum_open(a):0);

    setlength(a, 6);
    writeln('grow ', length(a):0, ' ', a[3]:0, ' ', a[4]:0, ' ', a[5]:0);

    { 2D dynamic array }
    setlength(g, 2, 3);
    tot := 0;
    for i := 0 to high(g) do
        for j := 0 to high(g[i]) do
            g[i][j] := i * 10 + j;
    for i := 0 to high(g) do
        for j := 0 to high(g[i]) do
            tot := tot + g[i][j];
    writeln('2d ', length(g):0, ' ', length(g[0]):0, ' ', tot:0);

    { Static array length }
    writeln('static ', length(st):0);

    { Structured record function return }
    p := make_pair(7, 9);
    writeln('pair ', p.a:0, ' ', p.b:0);

    { Function called as statement }
    gv := 10;
    bump_global(gv);
    writeln('stmt ', gv:0);

    { FillChar and Move }
    fillchar(buf1, sizeof(buf1), 65);
    fillchar(buf2, sizeof(buf2), 0);
    move(buf1, buf2, 4);
    writeln('mem ', buf2[0]:0, ' ', buf2[3]:0, ' ', buf2[4]:0);

    { String and math helpers }
    s := concat('Ab', 'C', 'd');
    writeln('str ', lowercase(s), ' ', upcase(s), ' ', strtoint('-42'):0);
    setlength(s, 2);
    writeln('slen ', length(s):0, ' ', s);
    writeln('math ', floor(3.7):0, ' ', floor(-3.2):0, ' ', ceil(3.2):0, ' ',
            ceil(-3.7):0, ' ', round(power(2.0, 5.0)):0, ' ',
            min(8, 3):0, ' ', max(8, 3):0);
end.
