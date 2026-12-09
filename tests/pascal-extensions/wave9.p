program wave9(output);

uses SysUtils, Math, StrUtils, DateUtils;

const
    Half = 1 / 2;
    Root2 = sqrt(2.0);
    Ten = round(sqrt(100.0));
    P8 = round(power(2, 3));
    L2 = round(log2(8.0));
    L10 = round(log10(100.0));
    NextC = succ('a', 2);
    UpZ = upcase('z');
    LoA = lowercase('A');
    MaxC = max(12, 34);
    MinC = min(12, 34);
    DQ = "double-quoted";

type
    TBinOp = function(a, b: integer): integer;
    TAction = procedure(x: integer);
    TPoint = record
        x, y: integer;
        tag: string[8];
    end;

const
    Origin: TPoint = (x: 10; y: 20; tag: 'P');
    Pts: array[1..2] of TPoint = (
        (x: 1; y: 2; tag: 'A'),
        (x: 3; y: 4; tag: 'B')
    );

var
    garr: array[1..3] of integer = (100, 200, 300);
    gpt: TPoint = (x: 42; y: 99; tag: 'G');
    ops: array[1..2] of TBinOp;
    op: TBinOp;
    act: TAction;
    dyn: array of integer;
    dt: TDateTime;
    cbuf: packed array[0..5] of char;
    pc: PChar;
    s: set of 0..15;
    mp: ^integer;
    tv: integer;
    sv, cv: real;
    i, acc: integer;

label
    done;

function Add(a, b: integer): integer;
begin
    Add := a + b;
end;

function Mul(a, b: integer): integer;
begin
    Mul := a * b;
end;

procedure Bump(x: integer);
begin
    acc := acc + x;
end;

function Apply(f: TBinOp; a, b: integer): integer;
begin
    Apply := f(a, b);
end;

function SelfSum(n: integer): integer;
var
    k: integer;
begin
    SelfSum := 0;
    for k := 1 to n do
        SelfSum := SelfSum + k;
end;

procedure TestLocalInit;
var
    la: array[1..3] of integer = (7, 8, 9);
    lp: TPoint = (x: 5; y: 6; tag: 'L');
begin
    writeln('local:', la[1]:0, ',', la[2]:0, ',', la[3]:0, ' ', lp.x:0, ',', lp.y:0, ',', lp.tag);
end;

begin
    { 1. Compile-time real & builtin folding }
    writeln('const:', Ten:0, ',', P8:0, ',', L2:0, ',', L10:0, ',', NextC, UpZ, LoA, ',', MinC:0, ',', MaxC:0, ' ', Half:0:2, ' ', Root2:0:4);
    writeln('dq:', DQ);

    { 2. Format }
    writeln(Format('fmt:%04d|%-5s|%.2f|%X|%c|%%', [42, 'hi', 3.14159, 255, 'Q']));
    writeln(Format('idx:%1:s-%0:d nested:%2:s', [7, 'ok', Format('[%d]', [9])]));
    writeln(Format('plain', []));

    { 3. Procedural / functional types }
    op := nil;
    writeln('nil:', op = nil, ',', op <> nil);
    op := Add;
    writeln('add:', op(3, 4):0, ' apply:', Apply(op, 5, 6):0, ' ptr:', Apply(@Mul, 3, 5):0);
    ops[1] := Add;
    ops[2] := @Mul;
    writeln('arr:', ops[1](2, 3):0, ',', ops[2](2, 3):0);
    acc := 0;
    act := @Bump;
    act(11);
    act(31);
    writeln('act:', acc:0);

    { 4. Typed constant records & initialized var arrays/records }
    writeln('rec:', Origin.x:0, ',', Origin.y:0, ',', Origin.tag,
            ' pts:', Pts[1].x:0, Pts[1].tag, ',', Pts[2].y:0, Pts[2].tag);
    writeln('gvar:', garr[1]:0, ',', garr[2]:0, ',', garr[3]:0, ' ', gpt.x:0, ',', gpt.y:0, ',', gpt.tag);
    TestLocalInit;

    { 5. Dynamic array literals }
    dyn := [10, 20, 30, 40];
    write('dyn(', length(dyn):0, '):');
    for i := 0 to high(dyn) do
        write(' ', dyn[i]:0);
    writeln;
    dyn := [];
    writeln('dyn0:', length(dyn):0);

    { 6. Math, string, date, PChar builtins }
    writeln('math:', Int(3.75):0:1, ',', Frac(3.75):0:2, ',',
            round(Log10(1000.0)):0, ',', round(Log2(16.0)):0, ',',
            round(ArcTan2(1.0, 1.0) * 1000):0);
    writeln('str:', IntToHex(48879, 4), '|', FloatToStr(12.5), '|', StrToFloat('3.25'):0:2);
    writeln('trim:[', Trim('  ab  '), '][', TrimLeft('  ab  '), '][', TrimRight('  ab  '), ']');
    writeln('rep:', StringOfChar('*', 4), '|', DupeString('ab', 3), '|', Numb2USA('1234567'));
    dt := EncodeDate(2000, 1, 1);
    writeln('date:', round(dt):0);
    cbuf[0] := 'H'; cbuf[1] := 'i'; cbuf[2] := '!'; cbuf[3] := #0;
    pc := @cbuf[0];
    writeln('pchar:', pc);

    { 7. Set Include/Exclude, Assigned, GetMem/FreeMem, TryStrToInt, Bsf/Bsr, Sign, SinCos, PosEx, SelfSum }
    s := [1, 3];
    Include(s, 5);
    Exclude(s, 1);
    writeln('set:', (1 in s), ',', (3 in s), ',', (5 in s));
    op := @Mul;
    writeln('asgn:', Assigned(op), ',', Assigned(nil));
    GetMem(mp, sizeof(integer));
    mp^ := 77;
    writeln('mem:', Assigned(mp), ',', mp^:0);
    FreeMem(mp, sizeof(integer));
    writeln('mem2:', Assigned(mp));
    writeln('try:', TryStrToInt('123', tv), ',', tv:0, ',', TryStrToInt('abc', tv));
    writeln('bit:', BsfDWord(40):0, ',', BsrDWord(40):0, ',', BsfDWord(0):0);
    writeln('sgn:', Sign(-5):0, ',', Sign(0):0, ',', Sign(3.5):0, ',', PosEx('ab', 'abxxab', 3):0);
    SinCos(0.0, sv, cv);
    writeln('sc:', sv:0:1, ',', cv:0:1, ' self:', SelfSum(5):0);

    { 8. Identifier labels & late label section }
    i := 1;
    goto done;
    i := 999;
done:
    writeln('label:', i:0);
end.
