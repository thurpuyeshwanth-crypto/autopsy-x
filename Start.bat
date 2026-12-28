@echo off
title AUTOPSY X
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import fastapi, uvicorn" >nul 2>nul && goto run

echo First start: installing what AUTOPSY needs. This takes about a minute and needs internet.
"%PY%" -m pip --version >nul 2>nul && goto install
py -3 -m venv --clear .venv 2>nul || python -m venv --clear .venv 2>nul || goto nopython

:install
"%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt || goto noinstall

:run
"%PY%" app.py
goto end

:nopython
echo.
echo Python was not found. Install it from https://www.python.org/downloads/
echo Tick "Add python.exe to PATH" in the installer, then start this file again.
goto end

:noinstall
echo.
echo The installation did not finish. Check your internet connection, then start this file again.

:end
pause
