#!/bin/bash

# Rails Patch Automation Setup Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}Rails Patch Automation - Initial Setup${NC}"
echo "========================================"
echo ""

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | grep -oE '[0-9]+\.[0-9]+')
required_version="3.7"

if (( $(echo "$python_version < $required_version" | bc -l) )); then
    echo -e "${RED}Error: Python $required_version or higher is required (found $python_version)${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Python $python_version${NC}"

# Check Ruby
echo "Checking Ruby..."
if command -v ruby &> /dev/null; then
    ruby_version=$(ruby --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)
    echo -e "${GREEN}✓ Ruby $ruby_version${NC}"
else
    echo -e "${RED}✗ Ruby not found - please install Ruby${NC}"
    exit 1
fi

# Check Git
echo "Checking Git..."
if command -v git &> /dev/null; then
    git_version=$(git --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)
    echo -e "${GREEN}✓ Git $git_version${NC}"
else
    echo -e "${RED}✗ Git not found - please install Git${NC}"
    exit 1
fi

# Check Bundler
echo "Checking Bundler..."
if command -v bundle &> /dev/null; then
    bundler_version=$(bundle --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
    echo -e "${GREEN}✓ Bundler $bundler_version${NC}"
else
    echo -e "${YELLOW}⚠ Bundler not found - installing...${NC}"
    gem install bundler
fi

echo ""
echo "Setting up Python virtual environment..."

# Create virtual environment
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${BLUE}ℹ Virtual environment already exists${NC}"
fi

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --quiet --upgrade pip

# Install dependencies
echo "Installing Python dependencies..."
pip install --quiet -r requirements.txt
echo -e "${GREEN}✓ Dependencies installed${NC}"

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo ""
    echo "Creating .env file from template..."
    cp env.example .env
    echo -e "${YELLOW}⚠ Please edit .env file with your configuration:${NC}"
    echo ""
    echo "  Required:"
    echo "  - GITHUB_TOKEN: Your GitHub personal access token"
    echo ""
    echo "  Optional:"
    echo "  - GEMINI_API_KEY: For enhanced PR descriptions"
    echo "  - SLACK_WEBHOOK_URL: For notifications"
    echo ""
    echo -e "${YELLOW}Edit the file with: ${NC}${BLUE}nano .env${NC}"
else
    echo -e "${GREEN}✓ .env file already exists${NC}"
fi

# Make scripts executable
chmod +x run_patch.sh batch_patch.py rails_patch_automation.py utils.py

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ Setup completed successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "Next steps:"
echo "1. Edit .env file with your GitHub token"
echo "2. Run a test with: ./run_patch.sh <repo_url>"
echo ""
echo "Example:"
echo "  ./run_patch.sh https://github.com/your-org/your-rails-app"
echo ""

# Deactivate virtual environment
deactivate
