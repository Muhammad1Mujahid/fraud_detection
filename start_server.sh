#!/bin/bash
# PayShield - Start Backend Server (Linux/macOS)

cd "$(dirname "$0")"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║      PayShield Backend Starting...       ║"
echo "╚══════════════════════════════════════════╝"
echo ""
echo "  API URL:      http://localhost:5000"
echo "  Health Check: http://localhost:5000/api/health"
echo "  Admin Stats:  http://localhost:5000/api/admin/stats"
echo ""
echo "  Open frontend/index.html in your browser"
echo "  Press Ctrl+C to stop"
echo ""

cd backend
python app.py
