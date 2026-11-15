@echo off
setlocal EnableDelayedExpansion

echo =============================================
echo      Z-WAIF Avatar System Launcher
echo =============================================
echo.

REM Get the current directory of the batch file
set "SCRIPT_DIR=%~dp0"
echo Script directory: %SCRIPT_DIR%

REM Check if .env file exists
if exist "%SCRIPT_DIR%.env" (
    echo [OK] Found .env configuration file
) else (
    echo [WARNING] No .env file found - using default settings
    echo [INFO] Copy avatar_env_template.txt to .env to customize settings
)

echo.
echo =============================================
echo      Avatar System Pre-flight Check
echo =============================================
echo.

REM Check for Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found! Please install Python 3.8+ and try again.
    pause
    exit /b 1
) else (
    echo [OK] Python installation found
)

REM Check for requirements.txt
if exist "%SCRIPT_DIR%requirements.txt" (
    echo [OK] Requirements file found
) else (
    echo [WARNING] requirements.txt not found - dependencies may not be installed
)

REM Check for main avatar system files
if exist "%SCRIPT_DIR%utils\vnyan_integration.py" (
    echo [OK] VNyan integration module found
) else (
    echo [ERROR] VNyan integration module missing!
)

if exist "%SCRIPT_DIR%utils\vtuber_integration.py" (
    echo [OK] VTube Studio v2.2.1 integration module found
) else (
    echo [ERROR] VTube Studio v2.2.1 integration module missing!
)

if exist "%SCRIPT_DIR%utils\unified_avatar_controller.py" (
    echo [OK] Unified Avatar Controller found
) else (
    echo [ERROR] Unified Avatar Controller missing!
)

if exist "%SCRIPT_DIR%utils\avatar_system_manager.py" (
    echo [OK] Avatar System Manager found
) else (
    echo [ERROR] Avatar System Manager missing!
)

echo.
echo =============================================
echo      Activating Virtual Environment
echo =============================================
echo.

REM Activate the virtual environment if it exists
if exist "%SCRIPT_DIR%venv\Scripts\activate" (
    echo [INFO] Activating virtual environment...
    call "%SCRIPT_DIR%venv\Scripts\activate"
    echo [OK] Virtual environment activated
) else (
    echo [INFO] No virtual environment found - using system Python
)

echo.
echo =============================================
echo      Starting Z-WAIF Avatar System
echo =============================================
echo.
echo [INFO] Initializing the following systems:
echo   - Enhanced Logging System
echo   - Emotion Detection Engine  
echo   - VTube Studio v2.2.1 Integration
echo   - VNyan Advanced Integration
echo   - Unified Avatar Controller
echo   - Background Behaviors Engine
echo.
echo [INFO] Starting main application...
echo.

REM Run the main application
python "%SCRIPT_DIR%main.py"

REM Check the exit code
if %errorlevel% neq 0 (
    echo.
    echo =============================================
    echo              ERROR OCCURRED
    echo =============================================
    echo.
    echo [ERROR] Z-WAIF exited with error code: %errorlevel%
    echo.
    echo Common solutions:
    echo   1. Check if VNyan is running with WebSocket enabled on port 8000
    echo   2. Verify .env configuration matches your setup
    echo   3. Ensure all dependencies are installed: pip install -r requirements.txt
    echo   4. Check the console output above for specific error messages
    echo.
) else (
    echo.
    echo =============================================
    echo          NORMAL SHUTDOWN
    echo =============================================
    echo.
    echo [INFO] Z-WAIF Avatar System shut down normally
)

echo.
echo =============================================
echo      Avatar System Status Summary
echo =============================================
echo.
echo [INFO] Session completed. Check logs for details:
echo   - System logs: utils/logs/
echo   - Performance logs: performance.log
echo   - Debug logs: LiveLog.json
echo.
echo Press any key to exit...
pause >nul

endlocal
