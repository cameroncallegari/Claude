#!/bin/bash
set -e

# Self-Prompting AI — Mac Installer
# Usage: bash install.sh

CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo ""
echo -e "${CYAN}╔══════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║  🤖 Self-Prompting AI — Mac Installer    ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════╝${NC}"
echo ""

# ─── Check Python version ──────────────────────────────────────────────────

echo -e "${CYAN}Checking Python version...${NC}"
if command -v python3 &>/dev/null; then
    PYTHON=$(command -v python3)
    VERSION=$($PYTHON --version 2>&1 | awk '{print $2}')
    MAJOR=$(echo "$VERSION" | cut -d. -f1)
    MINOR=$(echo "$VERSION" | cut -d. -f2)
    if [ "$MAJOR" -lt 3 ] || { [ "$MAJOR" -eq 3 ] && [ "$MINOR" -lt 11 ]; }; then
        echo -e "${RED}Python 3.11+ required (found $VERSION). Install via: brew install python@3.12${NC}"
        exit 1
    fi
    echo -e "${GREEN}✓ Python $VERSION${NC}"
else
    echo -e "${RED}Python 3 not found. Install via: brew install python@3.12${NC}"
    exit 1
fi

# ─── Check for pip ─────────────────────────────────────────────────────────

echo -e "${CYAN}Checking pip...${NC}"
if ! $PYTHON -m pip --version &>/dev/null; then
    echo -e "${RED}pip not found. Run: $PYTHON -m ensurepip --upgrade${NC}"
    exit 1
fi
echo -e "${GREEN}✓ pip found${NC}"

# ─── Install dependencies ──────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo -e "${CYAN}Installing dependencies from requirements.txt...${NC}"
$PYTHON -m pip install -q -r "$SCRIPT_DIR/requirements.txt"
echo -e "${GREEN}✓ Dependencies installed${NC}"

# ─── Set up data directory ─────────────────────────────────────────────────

DATA_DIR="$HOME/.self_prompting_ai"
mkdir -p "$DATA_DIR"
echo -e "${GREEN}✓ Data directory: $DATA_DIR${NC}"

# ─── API key setup ─────────────────────────────────────────────────────────

echo ""
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo -e "${YELLOW}ANTHROPIC_API_KEY is not set.${NC}"
    echo -e "Get your key at: ${CYAN}https://console.anthropic.com${NC}"
    echo ""
    read -rp "Paste your Anthropic API key (or press Enter to skip): " INPUT_KEY
    if [ -n "$INPUT_KEY" ]; then
        SHELL_RC=""
        if [ -f "$HOME/.zshrc" ]; then
            SHELL_RC="$HOME/.zshrc"
        elif [ -f "$HOME/.bashrc" ]; then
            SHELL_RC="$HOME/.bashrc"
        elif [ -f "$HOME/.bash_profile" ]; then
            SHELL_RC="$HOME/.bash_profile"
        fi

        if [ -n "$SHELL_RC" ]; then
            # Remove any existing ANTHROPIC_API_KEY line and re-add
            grep -v "ANTHROPIC_API_KEY" "$SHELL_RC" > "${SHELL_RC}.tmp" && mv "${SHELL_RC}.tmp" "$SHELL_RC"
            echo "export ANTHROPIC_API_KEY='$INPUT_KEY'" >> "$SHELL_RC"
            export ANTHROPIC_API_KEY="$INPUT_KEY"
            echo -e "${GREEN}✓ API key saved to $SHELL_RC${NC}"
        else
            export ANTHROPIC_API_KEY="$INPUT_KEY"
            echo -e "${YELLOW}⚠ No shell RC file found. Add this to your shell config:${NC}"
            echo -e "  export ANTHROPIC_API_KEY='$INPUT_KEY'"
        fi
    else
        echo -e "${YELLOW}⚠ Skipping. Set ANTHROPIC_API_KEY before running the AI.${NC}"
    fi
else
    echo -e "${GREEN}✓ ANTHROPIC_API_KEY is set${NC}"
fi

# ─── Create launcher script ────────────────────────────────────────────────

LAUNCHER="/usr/local/bin/ai"
echo ""
echo -e "${CYAN}Creating launcher at $LAUNCHER...${NC}"

# Check if we can write to /usr/local/bin
if [ -w "/usr/local/bin" ] || sudo -n true 2>/dev/null; then
    cat > /tmp/ai_launcher << EOF
#!/bin/bash
exec $PYTHON "$SCRIPT_DIR/main.py" "\$@"
EOF
    if [ -w "/usr/local/bin" ]; then
        mv /tmp/ai_launcher "$LAUNCHER"
    else
        sudo mv /tmp/ai_launcher "$LAUNCHER"
    fi
    chmod +x "$LAUNCHER" 2>/dev/null || sudo chmod +x "$LAUNCHER"
    echo -e "${GREEN}✓ Launcher created: run [ai] from anywhere${NC}"
else
    echo -e "${YELLOW}⚠ Cannot write to /usr/local/bin without sudo.${NC}"
    echo -e "  To create a global launcher run:"
    echo -e "  ${CYAN}sudo bash $SCRIPT_DIR/install.sh${NC}"
    echo -e "  Or run directly: ${CYAN}$PYTHON $SCRIPT_DIR/main.py${NC}"
fi

# ─── Done ──────────────────────────────────────────────────────────────────

echo ""
echo -e "${GREEN}╔══════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  ✓ Installation complete!                ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════╝${NC}"
echo ""
echo -e "Start the AI:  ${CYAN}ai${NC}           (if launcher was created)"
echo -e "Or directly:   ${CYAN}python3 $SCRIPT_DIR/main.py${NC}"
echo -e "One-shot goal: ${CYAN}ai --goal \"organize my downloads\"${NC}"
echo -e "Show thinking: ${CYAN}ai --think${NC}"
echo ""
