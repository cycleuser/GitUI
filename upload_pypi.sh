#!/bin/bash
# GitUI PyPI Upload Script for Unix/Linux/macOS
# Usage: ./upload_pypi.sh [--test]

set -e

echo "GitUI PyPI Upload Script"
echo "========================"

# Check if we're in the project root
if [ ! -f "pyproject.toml" ]; then
    echo "Error: pyproject.toml not found. Please run from project root."
    exit 1
fi

# Clean previous builds
echo "Cleaning previous builds..."
rm -rf dist/ build/ *.egg-info gitui/*.egg-info

# Install build dependencies
echo "Installing build dependencies..."
pip install --upgrade build twine

# Build the package
echo "Building package..."
python -m build

# Check the package
echo "Checking package..."
twine check dist/*

# Upload to PyPI
if [ "$1" == "--test" ]; then
    echo "Uploading to TestPyPI..."
    twine upload --repository testpypi dist/*
    echo ""
    echo "Package uploaded to TestPyPI!"
    echo "Install with: pip install --index-url https://test.pypi.org/simple/ gitui"
else
    echo "Uploading to PyPI..."
    twine upload dist/*
    echo ""
    echo "Package uploaded to PyPI!"
    echo "Install with: pip install gitui"
fi

echo ""
echo "Done!"