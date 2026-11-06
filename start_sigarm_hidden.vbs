' ============================================================
'  SIGARM - launcher sin ventana (usado por Inicio de Windows)
'  Puerto 8003. El 8001 queda libre para Packet Tracer.
'  El 8000 pertenece a otro proyecto: no se toca.
' ============================================================
Set shell = CreateObject("WScript.Shell")
shell.Run "cmd /c ""D:\PROYECTOS\GRECCOCLAUDE\start_sigarm.cmd""", 0, False
