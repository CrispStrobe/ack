program wave10(output);

uses SysUtils, Math, DateUtils, Crt;

const
    D90 = DegToRad(90.0);
    R180 = round(RadToDeg(3.14159265358979323846));
    IP3 = round(IntPower(2.0, 5));

var
    sa: array[-2..2] of integer = (5, 1, 4, 2, 3);
    da: TIntegerArray;
    ra: array[1..3] of double = (1.5, 2.5, 3.0);
    s, t: string;
    a, b, y, mo, d, h, mi, sec, ms: integer;
    x: double;
    dt: TDateTime;

function SumOpen(const arr: array of integer): integer;
var
    i, tot: integer;
begin
    tot := 0;
    for i := low(arr) to high(arr) do
        tot := tot + arr[i];
    SumOpen := tot;
end;

procedure SortOpen(var arr: array of integer);
var
    i, j, tmp: integer;
begin
    for i := 0 to high(arr) do
        for j := i + 1 to high(arr) do
            if arr[j] < arr[i] then
            begin
                tmp := arr[i];
                arr[i] := arr[j];
                arr[j] := tmp;
            end;
end;

procedure Compute(a: integer; out res: integer; factor: integer = 10);
begin
    res := a * factor;
end;

function Greet(who: string = 'world'; times: integer = 2): string;
begin
    Greet := DupeString(who + '!', times);
end;

begin
    { 1. Static array & open-array literals passed to open-array params (const and var) }
    writeln('sum1:', SumOpen(sa):0, ' sum2:', SumOpen([10, 20, 30]):0);
    SortOpen(sa);
    writeln('sorted:', sa[-2]:0, ',', sa[-1]:0, ',', sa[0]:0, ',', sa[1]:0, ',', sa[2]:0);
    da := [7, 8, 9];
    writeln('mathsum:', Sum(da):0, ' ', Sum(ra):0:1);

    { 2. out params and default parameter values }
    Compute(6, a);
    Compute(6, b, 3);
    writeln('def:', a:0, ',', b:0, ' ', Greet(), ' ', Greet('hi', 1));

    { 3. WriteStr, ReadStr, formatted Str }
    t := 'Hello';
    WriteStr(s, 11:4, '|', 7.5:5:2, '|', true, '|', t:6);
    writeln('ws:', s);
    ReadStr('  -42  3.25 tail', a, x, s);
    writeln('rs:', a:0, '|', x:0:2, '|', Trim(s));
    Str(3.14159:6:2, s);
    writeln('strf:[', s, ']');

    { 4. Date/Time & FormatDateTime }
    dt := EncodeDate(2000, 1, 1) + EncodeTime(13, 5, 9, 250);
    DecodeDate(dt, y, mo, d);
    DecodeTime(dt, h, mi, sec, ms);
    writeln('dt:', y:0, '-', mo:0, '-', d:0, ' ', h:0, ':', mi:0, ':', sec:0, '.', ms:0, ' dow:', DayOfWeek(dt):0);
    writeln('fdt:', FormatDateTime('yyyy-mm-dd ddd hh:nn:ss.zzz', dt));

    { 5. Math, short-circuit keywords, IOResult, KeyPressed }
    writeln('trig:', D90:0:4, '|', R180:0, '|', IP3:0, '|',
            round(RadToDeg(ArcSin(0.5))):0, '|', round(RadToDeg(ArcCos(0.5))):0, '|',
            Tan(DegToRad(45.0)):0:2);
    writeln('sc:', (true and_then (1 < 2)), ',', (false or_else (3 > 2)), ',', IOResult:0, ',', KeyPressed);
end.
