@echo off
rem Build and run the SqlSafe.h unit tests with the DLLs' toolset (v142, x86). Output in build\sqlsafe-test.
setlocal
set ROOT=%~dp0..\..
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvarsall.bat" x86 -vcvars_ver=14.29 >nul || exit /b 2
if not exist "%ROOT%\build\sqlsafe-test" mkdir "%ROOT%\build\sqlsafe-test"
cl /nologo /EHsc /W4 /WX /D_CRT_SECURE_NO_WARNINGS /Fo"%ROOT%\build\sqlsafe-test\\" /Fe"%ROOT%\build\sqlsafe-test\test_sqlsafe.exe" "%~dp0test_sqlsafe.cpp" || exit /b 3
"%ROOT%\build\sqlsafe-test\test_sqlsafe.exe"
exit /b %ERRORLEVEL%
