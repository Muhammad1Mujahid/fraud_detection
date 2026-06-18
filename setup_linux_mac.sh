#!/bin/bash
# ============================================================
# PayShield - Automated Setup Script (Linux / macOS)
# ============================================================
set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo ""
echo -e "${BLUE}╔══════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   PayShield - Fraud Detection Setup  ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════╝${NC}"
echo ""

# ── 1. Python check ────────────────────────────────────────
echo -e "${YELLOW}[1/5] Checking Python...${NC}"
if ! command -v python3 &>/dev/null; then
    echo -e "${RED}ERROR: Python 3 not found. Install from https://www.python.org${NC}"
    exit 1
fi
PYTHON_VERSION=$(python3 --version 2>&1)
echo -e "${GREEN}✓ $PYTHON_VERSION${NC}"

# ── 2. Tesseract OCR ───────────────────────────────────────
echo -e "${YELLOW}[2/5] Checking Tesseract OCR...${NC}"
if ! command -v tesseract &>/dev/null; then
    echo -e "${YELLOW}Tesseract not found. Installing...${NC}"
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        sudo apt-get update -qq
        sudo apt-get install -y tesseract-ocr
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        if command -v brew &>/dev/null; then
            brew install tesseract
        else
            echo -e "${RED}ERROR: Install tesseract manually: brew install tesseract${NC}"
            exit 1
        fi
    fi
else
    echo -e "${GREEN}✓ $(tesseract --version 2>&1 | head -1)${NC}"
fi

# ── 3. Virtual environment ─────────────────────────────────
echo -e "${YELLOW}[3/5] Creating Python virtual environment...${NC}"
cd "$(dirname "$0")"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${GREEN}✓ Virtual environment already exists${NC}"
fi
source venv/bin/activate

# ── 4. Python packages ─────────────────────────────────────
echo -e "${YELLOW}[4/5] Installing Python packages...${NC}"
pip install --upgrade pip --quiet
pip install -r backend/requirements.txt
echo -e "${GREEN}✓ All packages installed${NC}"

# ── 5. Sample screenshots ──────────────────────────────────
echo -e "${YELLOW}[5/5] Generating sample test screenshots...${NC}"
python3 sample_screenshots/generate_samples.py
echo -e "${GREEN}✓ Sample screenshots ready${NC}"

echo ""
echo -e "${GREEN}╔══════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║          Setup Complete! ✅              ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════╝${NC}"
echo ""
echo -e "  ${BLUE}1.${NC} Start backend:  ${YELLOW}bash start_server.sh${NC}"
echo -e "  ${BLUE}2.${NC} Open browser:   ${YELLOW}open frontend/index.html${NC}"
echo ""
