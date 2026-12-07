MODULE hello;

(* Modula-2 on win32. *)

FROM InOut IMPORT WriteString, WriteInt, WriteLn;

VAR
	i, n: INTEGER;

BEGIN
    WriteString("Hello from Modula-2 on win32");
    WriteLn;
    n := 0;
    FOR i := 1 TO 10 DO
        n := n + i
    END;
    WriteString("sum 1..10 = ");
    WriteInt(n, 1);
    WriteLn
END hello.
