MODULE m2openarray;
(* Minimal reproducer for the remaining linuxarm failure: any Modula-2
   procedure with an ARRAY OF CHAR (open array) parameter segfaults on
   ARM.  WriteLn alone works; WriteString and WriteInt die.  See
   NOTES-ARM.md, "M4 — Modula-2 open arrays".
*)
IMPORT InOut;
BEGIN
	InOut.WriteString("hi");
	InOut.WriteLn
END m2openarray.
