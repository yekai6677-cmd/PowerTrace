@echo off
setlocal
pushd "%~dp0"
python -B r3.py
if errorlevel 1 pause
popd
