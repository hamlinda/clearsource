#!/bin/bash

# Networked Plagiarism Detection Service Startup Script
# Safe against PyO3 compilation warnings on newer Python runtimes

set -e

WORKSPACE_DIR="/home/dlh/dlhdev/plagarism"
cd "$WORKSPACE_DIR"

echo "=================================================="
echo "Starting Plagiarism Detection Service Setup..."
echo "=================================================="

# 1. Virtual Environment Setup
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

echo "Activating virtual environment..."
source .venv/bin/activate

# 2. Dependency Management
# Export flag to bypass PyO3 maximum supported python version checks
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1

echo "Upgrading pip..."
pip install --upgrade pip

echo "Installing required Python dependencies..."
pip install -r requirements.txt

# 3. Server Startup
echo "Starting backend web server in the background..."
if [ -f "server.pid" ]; then
    PID=$(cat server.pid)
    if ps -p "$PID" > /dev/null; then
        echo "⚠️ Server is already running with PID $PID."
        echo "Please run ./shutdown.sh to stop it first."
        exit 1
    else
        rm server.pid
    fi
fi

# Run main module in the background
nohup python3 -m src.main > backend.log 2>&1 &
NEW_PID=$!
echo $NEW_PID > server.pid

echo "=================================================="
echo "✅ Setup and Startup complete!"
echo "Server is running in background with PID: $NEW_PID"
echo "Log file: backend.log"
echo "--------------------------------------------------"
echo "🌐 Open your browser and navigate to:"
echo "   http://<YOUR_IP_ADDRESS>:8004"
echo "=================================================="
