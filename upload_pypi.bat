@echo off
REM GitUI PyPI Upload Script for Windows
REM Usage: upload_pypi.bat [--test]

setlocal enabledelayedexpansion

echo GitUI PyPI Upload Script
echo ========================

REM Check if we're in the project root
if not exist "pyproject.toml" (
    echo Error: pyproject.toml not found. Please run from project root.
    exit /b 1
)

REM Clean previous builds
echo Cleaning previous builds...
if exist "dist" rmdir /s /q dist
if exist "build" rmdir /s /q build
for /d %%d in (*.egg-info) do rmdir /s /q "%%d"
for /d %%d in (gitui\*.egg-info) do rmdir /s /q "%%d"

REM Install build dependencies
echo Installing build dependencies...
pip install --upgrade build twine

REM Build the package
echo Building package...
python -m build

REM Check the package
echo Checking package...
twine check dist\*

REM Upload to PyPI
if "%1"=="--test" (
    echo Uploading to TestPyPI...
    twine upload --repository testpypi dist\*
    echo.
    echo Package uploaded to TestPyPI!
    echo Install with: pip install --index-url https://test.pypi.org/simple/ gitui
) else (
    echo Uploading to PyPI...
    twine upload dist\*
    echo.
    echo Package uploaded to PyPI!
    echo Install with: pip install gitui
)

echo.
echo Done!
endlocal