@echo off
setlocal
set H=C:\Users\Diego\Documents\bigfootfix
set VSHOME=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.51.36231
set SDKINC=C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0
set SDKLIB=C:\Program Files (x86)\Windows Kits\10\Lib\10.0.26100.0
set CL="%VSHOME%\bin\Hostx64\x64\cl.exe"
set INCS=/I"%VSHOME%\include" /I"%SDKINC%\um" /I"%SDKINC%\shared" /I"%SDKINC%\ucrt" /I"%H%\Detours\src" /I"%H%\OnlineFix-src\src"
set LIBS=/LIBPATH:"%VSHOME%\lib\x64" /LIBPATH:"%SDKLIB%\um\x64" /LIBPATH:"%SDKLIB%\ucrt\x64"
set SRCS=dllmain.cpp EosBridge.cpp Hook.cpp SteamApi.cpp SteamEnv.cpp AppIdStrategy.cpp PayloadLog.cpp MonoBridge.cpp PlayFabBridge.cpp PhotonBridge.cpp PhotonEmulator.cpp PhotonEnet.cpp PhotonProtocol.cpp PhotonServer.cpp TlsIntercept.cpp NetRedirect.cpp SteamRelay.cpp Diag.cpp
set DSRC=%H%\Detours\src
set OBJS=%H%\objs
if not exist %OBJS% mkdir %OBJS%
cd /d "%H%\OnlineFix-src\src"
%CL% /nologo /O2 /W3 /EHsc /std:c++20 /MT /DNOMINMAX /DWIN32_LEAN_AND_MEAN /DOPENSTEAMTOOL_LOGGING_ENABLED /c %SRCS% %INCS% /Fo%OBJS%\
if errorlevel 1 exit /b 1
%CL% /nologo /O2 /W3 /EHsc /std:c++20 /MT /DNOMINMAX /c "%DSRC%\detours.cpp" "%DSRC%\modules.cpp" "%DSRC%\disasm.cpp" "%DSRC%\image.cpp" "%DSRC%\creatwth.cpp" "%DSRC%\disolx64.cpp" %INCS% /Fo%OBJS%\
if errorlevel 1 exit /b 1
"%VSHOME%\bin\Hostx64\x64\link.exe" /nologo /DLL /OUT:"%H%\OnlineFix.dll" %OBJS%\*.obj %LIBS% user32.lib kernel32.lib advapi32.lib ws2_32.lib iphlpapi.lib psapi.lib shell32.lib ole32.lib winhttp.lib
endlocal
