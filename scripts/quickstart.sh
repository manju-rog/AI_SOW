#!/bin/bash
# Quick Start Script for SOW Generator

echo "=================================="
echo "SOW Generator - Quick Start"
echo "=================================="

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Download NLP models
echo "Downloading NLP models..."
python -m spacy download en_core_web_sm 2>/dev/null || echo "Spacy model already installed"

# Create .env if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env file and add your API keys!"
fi

# Run verification
echo ""
echo "Running setup verification..."
python scripts/verify_setup.py

echo ""
echo "=================================="
echo "Setup Complete!"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Edit .env and add your Anthropic API key"
echo "2. Place your SOW PDFs in data/real_sows/"
echo "3. Run: python -m src.analyzer"
echo "4. Run: python -m src.generator --num-sows 10"
echo "5. Run: streamlit run src/app.py"
echo ""
echo "For detailed instructions, see README.md"
echo "=================================="
