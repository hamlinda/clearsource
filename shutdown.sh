#!/bin/bash

# Networked Plagiarism Detection Service Shutdown Script

WORKSPACE_DIR="/home/dlh/dlhdev/plagarism"
cd "$WORKSPACE_DIR"

echo "=================================================="
echo "Shutting down Plagiarism Detection Service..."
echo "=================================================="

if [ -f "server.pid" ]; then
    PID=$(cat server.pid)
    if ps -p "$PID" > /dev/null; then
        echo "Found running server process with PID $PID. Terminating..."
        kill "$PID"
        
        # Wait up to 5 seconds for clean termination
        for i in {1..5}; do
            if ! ps -p "$PID" > /dev/null; then
                break
            fi
            sleep 1
        done
        
        if ps -p "$PID" > /dev/null; then
            echo "Force killing process $PID..."
            kill -9 "$PID"
        fi
        
        echo "✅ Server stopped successfully."
    else
        echo "⚠️ PID file found, but process $PID is not running."
    fi
    rm server.pid
else
    echo "⚠️ No running server PID file found."
fi

echo "=================================================="
