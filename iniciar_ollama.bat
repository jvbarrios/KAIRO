@echo off
setlocal

set "USERPROFILE=%~dp0local-profile"
set "OLLAMA_MODELS=%~dp0models"

"%~dp0ollama-runtime\ollama.exe" serve
