#!/bin/bash

# Rails Patch Automation Runner Script
# Usage: ./run_patch.sh <repo_url> [repo_name]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${GREEN}Rails Patch Automation${NC}"
echo "========================"

# Check if repo URL is provided
if [ -z "$1" ]; then
    echo -e "${RED}Error: Repository URL is required${NC}"
    echo "Usage: $0 <repo_url> [repo_name]"
    echo "Example: $0 https://github.com/owner/repo"
    exit 1
fi

REPO_URL=$1
REPO_NAME=${2:-""}

# Check if .env file exists
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo -e "${YELLOW}Warning: .env file not found${NC}"
    echo "Creating .env from env.example..."
    
    if [ -f "$SCRIPT_DIR/env.example" ]; then
        cp "$SCRIPT_DIR/env.example" "$SCRIPT_DIR/.env"
        echo -e "${RED}Please edit .env file with your GitHub token and other settings${NC}"
        exit 1
    else
        echo -e "${RED}Error: env.example file not found${NC}"
        exit 1
    fi
fi

# Check if virtual environment exists
if [ ! -d "$SCRIPT_DIR/venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv "$SCRIPT_DIR/venv"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source "$SCRIPT_DIR/venv/bin/activate"

# Install/update dependencies
echo "Installing/updating dependencies..."
pip install -q --upgrade pip
pip install -q -r "$SCRIPT_DIR/requirements.txt"

# Run the automation
echo ""
echo -e "${GREEN}Starting Rails patch automation for:${NC} $REPO_URL"
echo ""

if [ -z "$REPO_NAME" ]; then
    python "$SCRIPT_DIR/rails_patch_automation.py" "$REPO_URL"
else
    python "$SCRIPT_DIR/rails_patch_automation.py" "$REPO_URL" --repo-name "$REPO_NAME"
fi

EXITCODE=$?

# Deactivate virtual environment
deactivate

if [ $EXITCODE -eq 0 ]; then
    echo ""
    echo -e "${GREEN}✅ Automation completed successfully!${NC}"
else
    echo ""
    echo -e "${RED}❌ Automation failed. Check rails_patch.log for details.${NC}"
fi

exit $EXITCODE
