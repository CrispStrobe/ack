MODULE smoke;
FROM InOut IMPORT WriteString, WriteLn;
VAR i, sum: INTEGER;
BEGIN
    sum := 0;
    FOR i := 1 TO 10 DO sum := sum + i END;
    IF sum = 55 THEN WriteString('ACK smoke ok')
    ELSE WriteString('ACK smoke failed') END;
    WriteLn
END smoke.
