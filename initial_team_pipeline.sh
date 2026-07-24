#!/bin/bash

# FPL Data Pipeline Runner
# This script sets up a uv-managed venv and runs the complete FPL analysis pipeline

set -e  # Exit on any error

# Configuration
VENV_DIR=".venv"
PY_DEPS=("requests" "numpy")

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if uv is available
check_uv() {
    print_status "Checking for uv installation..."
    if ! command -v uv &> /dev/null; then
        print_error "uv not found. Install it from https://docs.astral.sh/uv/getting-started/installation/"
        exit 1
    fi
}

# Function to create the venv (if missing) and install dependencies
setup_venv() {
    print_status "Setting up venv: $VENV_DIR"
    if [[ ! -d "$VENV_DIR" ]]; then
        uv venv "$VENV_DIR"
    fi
    uv pip install --python "$VENV_DIR" "${PY_DEPS[@]}"
}

# Function to create directory structure
setup_directories() {
    print_status "Setting up directory structure..."
    mkdir -p data/original
    mkdir -p data
}

# Function to check if required Python files exist
check_files() {
    print_status "Checking for required Python files..."
    local required_files=("src/scraper.py" "src/data_cleaning.py" "src/selector.py" "src/helpers.py" "src/variables.py")
    local missing_files=()
    
    for file in "${required_files[@]}"; do
        if [[ ! -f "$file" ]]; then
            missing_files+=("$file")
        fi
    done
    
    if [[ ${#missing_files[@]} -gt 0 ]]; then
        print_error "Missing required files:"
        printf '  - %s\n' "${missing_files[@]}"
        exit 1
    fi
}

# Function to run a Python script with error handling
run_python_script() {
    local script_name="$1"
    print_status "Running $script_name..."
    uv run --python "$VENV_DIR" "$script_name"
    print_success "$script_name completed successfully"
}

# Main execution function
main() {
    echo "============================================"
    echo "  FPL Data Pipeline Runner"
    echo "============================================"
    echo ""
    
    # Pre-flight checks
    print_status "Performing pre-flight checks..."
    check_uv
    check_files
    setup_directories
    setup_venv
    print_success "All pre-flight checks passed"
    echo ""

    # Check Python version
    print_status "Checking Python environment..."
    uv run --python "$VENV_DIR" python --version
    echo ""
    
    # Record start time
    start_time=$(date +%s)
    
    # Step 1: Download data from FPL API
    echo "============================================"
    echo "  STEP 1: Data Scraping"
    echo "============================================"
    run_python_script "src/scraper.py"
    echo ""
    
    # Step 2: Clean and process the data
    echo "============================================"
    echo "  STEP 2: Data Cleaning"
    echo "============================================"
    run_python_script "src/data_cleaning.py"
    echo ""
    
    # Step 3: Select optimal team
    echo "============================================"
    echo "  STEP 3: Team Selection"
    echo "============================================"
    run_python_script "src/selector.py"
    echo ""
    
    # Calculate total time
    end_time=$(date +%s)
    total_time=$((end_time - start_time))
    
    # Final summary
    echo "============================================"
    echo "  PIPELINE COMPLETED SUCCESSFULLY!"
    echo "============================================"
    print_success "All steps completed in ${total_time} seconds"
    print_status "Output files generated:"
    echo "  - data/original/players.json (raw player data)"
    echo "  - data/original/teams.json (raw team data)"
    echo "  - data/original/fixtures.json (raw fixture data)"
    echo "  - data/filtered_players.json (cleaned player data)"
    echo "  - data/filtered_teams.json (cleaned team data)"
    echo "  - data/filtered_fixtures.json (cleaned fixture data)"
    echo "  - data/best_ownership_team_parallel.json (optimal team)"
    echo ""
    print_status "Check the console output above for your optimal FPL team!"
}

# Function to display help
show_help() {
    echo "FPL Data Pipeline Runner"
    echo ""
    echo "Usage: $0"
    echo ""
    echo "Options:"
    echo "  -h, --help    Show this help message"
    echo ""
    echo "Configuration:"
    echo "  Uses a uv-managed venv at ./$VENV_DIR (created automatically if missing)"
    echo ""
    echo "This script runs the complete FPL analysis pipeline:"
    echo "  1. Scrapes data from FPL API"
    echo "  2. Cleans and processes the data"
    echo "  3. Selects optimal team based on ownership"
}

# Handle command line arguments
case "${1:-}" in
    -h|--help)
        show_help
        exit 0
        ;;
    *)
        main
        ;;
esac