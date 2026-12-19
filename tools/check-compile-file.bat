@echo off
rem Compile-check a single Database.dll (or Clan.dll) .cpp file with cl /c matching Database.vcxproj (Release).
rem Intended for per-slice syntax checks without parallel MSBuild clashes on build/obj.
rem Usage (Git Bash): cmd //c "tools\check-compile-file.bat source\SrcDll\Database\K1.cpp"
rem Output: build\obj\check\<filename>\ (obj, msado15.tlh). Exit code = cl exit code.
setlocal
if "%~1"=="" (
  echo Usage: tools\check-compile-file.bat path\to\file.cpp
  exit /b 2
)
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvarsall.bat" x86 -vcvars_ver=14.29 >nul 2>&1
cd /d "%~dp0.."
set "SRC=%~f1"
set "OUT=%CD%\build\obj\check\%~n1"
if not exist "%OUT%" mkdir "%OUT%"
cl /nologo /c /utf-8 /W3 /wd4474 /O2 /Oi /Gy /MD /EHsc /GS ^
  /D_USE_32BIT_TIME_T /DWIN32 /D_WINDOWS /D_USRDLL /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_WARNINGS ^
  /DNDEBUG /D_WINDLL /D_MBCS ^
  /I "%~dp1." /I "%OUT%" /Fo"%OUT%\\" "%SRC%"
exit /b %ERRORLEVEL%
