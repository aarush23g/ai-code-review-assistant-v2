@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "BLACK_CACHE_DIR=%CD%\.venv-review\black-cache"
if not exist "%BLACK_CACHE_DIR%" mkdir "%BLACK_CACHE_DIR%"
".venv-review\Scripts\python.exe" -m black -W 1 %* app tests evaluation dashboard
set "result=%ERRORLEVEL%"
popd
exit /b %result%
