MODULE m;
FROM EM IMPORT TRP;
VAR a: ARRAY[0..4] OF INTEGER; i,sum:INTEGER;
BEGIN FOR i:=0 TO 4 DO a[i]:=i+1 END;
sum:=0;FOR i:=0 TO 4 DO sum:=sum+a[i]*a[i] END;
IF sum#55 THEN TRP(125) END
END m.
