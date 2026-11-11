@echo off
setlocal

REM Get the current directory of the batch file
set "SCRIPT_DIR=%~dp0"

REM Set the log file path
set "LOG_FILE=%SCRIPT_DIR%\log.txt"

REM Change to the script directory
cd /d "%SCRIPT_DIR%"

REM Check if the virtual environment is already activated
if not defined VIRTUAL_ENV (
    REM Create and activate the main virtual environment
    python -m venv venv
    call venv\Scripts\activate
)

REM Install core dependencies first
python -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118 2>> "%LOG_FILE%"
python -m pip install --upgrade pywin32
python -m pip install werkzeug==2.2.3 2>> "%LOG_FILE%"
python -m pip install flask==2.2.5 2>> "%LOG_FILE%"

REM Install whisper after core dependencies
python -m pip install git+https://github.com/openai/whisper.git 2>> "%LOG_FILE%"

REM Install the remaining dependencies
python -m pip install -r requirements.txt 2>> "%LOG_FILE%"

REM Execute the Python script (replace "main.py" with the actual file name) in background and capture output
start "" /B python "%SCRIPT_DIR%main.py" >> "%LOG_FILE%" 2>&1

REM Deactivate the virtual environment
deactivate

REM Display message
echo.
echo Batch file execution completed.

endlocal