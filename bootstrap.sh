#!/usr/bin/env bash
# bootstrap.sh — Set up QBR Creator for local development.
#
# Usage:
#   chmod +x bootstrap.sh
#   ./bootstrap.sh
#
# What this script does:
#   1. Verifies Python >= 3.13 is available
#   2. Creates a .venv virtual environment (if not already present)
#   3. Installs all project dependencies from requirements.txt
#   4. Copies .env.example → .env if .env does not yet exist
#   5. Creates required runtime directories (uploads/, outputs/, data_store/, assets/)
#   6. Prints how to start the API server and dashboard

set -euo pipefail

# ─── Colour helpers ───────────────────────────────────────────────────────────
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()    { echo -e "${CYAN}[bootstrap]${NC} $*"; }
success() { echo -e "${GREEN}[bootstrap]${NC} $*"; }
warn()    { echo -e "${YELLOW}[bootstrap]${NC} $*"; }
error()   { echo -e "${RED}[bootstrap] ERROR:${NC} $*" >&2; }

# ─── Project root ─────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo -e "${BOLD}╔══════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}║      QBR Creator — Local Bootstrap          ║${NC}"
echo -e "${BOLD}╚══════════════════════════════════════════════╝${NC}"
echo ""

# ─── 1. Verify Python >= 3.13 ─────────────────────────────────────────────────
info "Checking Python version..."

PYTHON_BIN=""
for candidate in python3.13 python3 python; do
    if command -v "$candidate" &>/dev/null; then
        version=$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
        major=$(echo "$version" | cut -d. -f1)
        minor=$(echo "$version" | cut -d. -f2)
        if [ "$major" -ge 3 ] && [ "$minor" -ge 13 ]; then
            PYTHON_BIN="$candidate"
            success "Found Python $version at $(command -v $candidate)"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    error "Python 3.13 or higher is required but was not found."
    echo ""
    echo "  Install options:"
    echo "    brew install python@3.13        (macOS / Homebrew)"
    echo "    pyenv install 3.13              (pyenv)"
    echo "    https://www.python.org/downloads/"
    exit 1
fi

# ─── 2. Create virtual environment ────────────────────────────────────────────
if [ -d ".venv" ]; then
    info "Virtual environment .venv already exists — skipping creation."
else
    info "Creating virtual environment .venv ..."
    "$PYTHON_BIN" -m venv .venv
    success ".venv created."
fi

# Activate venv for the rest of this script
# shellcheck source=/dev/null
source ".venv/bin/activate"

# ─── 3. Install dependencies ──────────────────────────────────────────────────
info "Upgrading pip..."
pip install --quiet --upgrade pip

info "Installing project dependencies from requirements.txt ..."
pip install --quiet -r requirements.txt
success "Dependencies installed."

# ─── 4. Copy .env.example → .env ─────────────────────────────────────────────
if [ -f ".env" ]; then
    info ".env already exists — skipping copy."
else
    if [ -f ".env.example" ]; then
        cp .env.example .env
        success ".env created from .env.example"
        warn "ACTION REQUIRED: Open .env and fill in your API keys and AWS credentials."
    else
        warn ".env.example not found — skipping .env creation."
    fi
fi

# ─── 5. Create runtime directories ───────────────────────────────────────────
info "Creating runtime directories..."
mkdir -p \
    data/uploads \
    data/outputs/pptx \
    data/outputs/insights_logs \
    data/outputs/snapshots \
    data/store/chroma \
    data/store/extracted \
    data/samples \
    assets
success "Runtime directories ready."

# ─── 6. Print next steps ──────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  Bootstrap complete!${NC}"
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "  ${BOLD}Activate the virtual environment:${NC}"
echo "    source .venv/bin/activate"
echo ""
echo -e "  ${BOLD}Start the API server:${NC}"
echo "    uvicorn app.main:app --reload --port 8080"
echo "    → http://localhost:8080"
echo "    → http://localhost:8080/docs  (Swagger UI)"
echo ""
echo -e "  ${BOLD}Start the Streamlit dashboard:${NC}"
echo "    streamlit run dashboard/overview.py"
echo "    → http://localhost:8501"
echo ""
echo -e "  ${BOLD}Run the ingestion CLI:${NC}"
echo "    python -m workers.ingestion_worker --file data/samples/BRAND123_2024Q4.csv"
echo ""
echo -e "  ${BOLD}Deploy to AWS:${NC}"
echo "    ./deploy.sh"
echo ""
