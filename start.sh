#!/bin/bash

# ClearSource Startup Script
# Safe against PyO3 compilation warnings on newer Python runtimes

set -e

WORKSPACE_DIR="/home/dlh/dlhdev/plagarism"
cd "$WORKSPACE_DIR"

echo "=================================================="
echo "Starting ClearSource Setup..."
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
pip install -r backend/requirements.txt

# 2.5 Frontend Setup
echo "Setting up Frontend..."
cd frontend
npm install serve
cd ..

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
export PYTHONPATH=. 
nohup python3 -m backend.api.app > backend.log 2>&1 &
NEW_PID=$!
echo $NEW_PID > server.pid

echo "Starting frontend server in the background..."
cd frontend
nohup npm start > frontend.log 2>&1 &
FRONTEND_PID=$!
echo $FRONTEND_PID > frontend.pid
cd ..

echo "=================================================="
echo "✅ Setup and Startup complete!"
echo "Backend Server is running in background with PID: $NEW_PID"
echo "Frontend Server is running in background with PID: $FRONTEND_PID"
echo "Log files: backend.log, frontend/frontend.log"
echo "--------------------------------------------------"
# Get the local IP address
LOCAL_IP=$(hostname -I | awk '{print $1}')
if [ -z "$LOCAL_IP" ]; then
    LOCAL_IP="127.0.0.1"
fi

echo "🌐 Open your browser and navigate to:"
echo "   http://$LOCAL_IP:4000"
echo "=================================================="
