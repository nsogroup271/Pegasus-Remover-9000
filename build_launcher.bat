@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
cd /d C:\Users\Diego\Documents\bigfootfix
cl /Fe:launcher_win32.exe launcher_win32.cpp /link shell32.lib user32.lib gdi32.lib
echo Done