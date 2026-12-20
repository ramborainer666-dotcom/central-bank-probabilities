Option Explicit

' Central Bank Probability Monitor
' Starts a separate hidden Python service, not a PowerShell session.
' On normal double-click, also installs a user-level Windows logon shortcut.
' No administrator rights required. --quiet suppresses opening browser on logon.

Dim sh, fso, root, url, status, silent, attempt
Dim launch, link, shortcut, installed, command, portOccupied, pyScript
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
pyScript = fso.BuildPath(root, "local_server.py")
url = "http://127.0.0.1:8766/dashboard/index.html"
silent = (WScript.Arguments.Count > 0)
If silent Then silent = (LCase(WScript.Arguments(0)) = "--quiet")

If Not fso.FileExists(pyScript) Or Not fso.FileExists(fso.BuildPath(root, "dashboard\index.html")) Then
  If Not silent Then MsgBox "Projektdateien fehlen. Bitte im richtigen Projektordner starten.", vbExclamation, "Central Bank Dashboard"
  WScript.Quit 1
End If

' Automatically set up user Startup shortcut; no separate installation step.
If Not silent Then
  On Error Resume Next
  link = fso.BuildPath(sh.SpecialFolders("Startup"), "Central Bank Dashboard.lnk")
  Set shortcut = sh.CreateShortcut(link)
  shortcut.TargetPath = sh.ExpandEnvironmentStrings("%SystemRoot%") & "\System32\wscript.exe"
  shortcut.Arguments = Chr(34) & WScript.ScriptFullName & Chr(34) & " --quiet"
  shortcut.WorkingDirectory = root
  shortcut.Description = "Central Bank Dashboard startet unsichtbar bei Windows Anmeldung"
  shortcut.Save
  installed = (Err.Number = 0)
  Err.Clear
  On Error GoTo 0
End If

status = CheckDashboard(url)
If status = 2 Then
  If Not silent Then MsgBox "Port 8766 ist durch einen anderen Server belegt. Dashboard wurde nicht gestartet.", vbExclamation, "Central Bank Dashboard"
  WScript.Quit 2
End If

If status <> 1 Then
  ' Windows Python Launcher for GUI: pyw.exe starts without a console.
  ' If that command is unavailable, fall back to py.exe in a hidden window.
  On Error Resume Next
  sh.Run "pyw.exe " & Quote(pyScript), 0, False
  Err.Clear
  On Error GoTo 0
  status = Poll(url, 20)
  If status = 0 Then
    On Error Resume Next
    sh.Run "cmd.exe /d /c py.exe " & Quote(pyScript), 0, False
    Err.Clear
    On Error GoTo 0
    status = Poll(url, 20)
  End If
End If

Select Case status
  Case 1
    If Not silent Then
      sh.Run "explorer.exe " & Quote(url), 1, False
      If Not installed Then MsgBox "Dashboard gestartet, aber Windows-Autostart konnte nicht eingerichtet werden.", vbExclamation, "Central Bank Dashboard"
    End If
  Case 2
    If Not silent Then MsgBox "Ein anderer Webserver belegt Port 8766. Prüfe deinen lokalen Server.", vbExclamation, "Central Bank Dashboard"
  Case Else
    If Not silent Then MsgBox "Dashboard-Server startet nicht. Prüfe dashboard-sync.log und teste in PowerShell: py local_server.py", vbCritical, "Central Bank Dashboard"
End Select

Function Quote(value)
  Quote = Chr(34) & value & Chr(34)
End Function

Function Poll(address, tries)
  Dim i, result
  Poll = 0
  For i = 1 To tries
    WScript.Sleep 500
    result = CheckDashboard(address)
    If result <> 0 Then Poll = result : Exit Function
  Next
End Function

Function CheckDashboard(address)
  Dim request, body, code
  CheckDashboard = 0
  On Error Resume Next
  Set request = CreateObject("WinHttp.WinHttpRequest.5.1")
  request.SetTimeouts 700, 700, 900, 900
  request.Open "GET", address, False
  request.Send
  If Err.Number <> 0 Then Err.Clear : Exit Function
  code = request.Status
  body = request.ResponseText
  If Err.Number <> 0 Then Err.Clear : Exit Function
  On Error GoTo 0
  If code <> 200 Then CheckDashboard = 2 : Exit Function
  If InStr(1,body,"Central Bank Probability Monitor",vbTextCompare)>0 Then
    CheckDashboard = 1
  Else
    CheckDashboard = 2
  End If
End Function
