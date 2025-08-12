#!/bin/bash

# FPL Data Pipeline Runner
# This script activates conda environment and runs the complete FPL analysis pipeline

set -e  # Exit on any error

# Configuration
CONDA_ENV_NAME="fpl_env"  # Change this to your conda environment name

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

# Function to check if conda is available
check_conda() {
    print_status "Checking for conda installation..."
    if ! command -v conda &> /dev/null; then
        print_error "Conda not found. Please ensure conda is installed and in your PATH."
        exit 1
    fi
}

# Function to check if environment exists
check_environment() {
    print_status "Checking conda environment: $CONDA_ENV_NAME"
    if ! conda env list | grep -q "^${CONDA_ENV_NAME} "; then
        print_error "Conda environment '${CONDA_ENV_NAME}' not found."
        print_status "Available environments:"
        conda env list
        exit 1
    fi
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
    python "$script_name"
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
    check_conda
    check_environment
    check_files
    setup_directories
    print_success "All pre-flight checks passed"
    echo ""
    
    # Initialize conda
    print_status "Initializing conda..."
    eval "$(conda shell.bash hook)"
    
    # Activate conda environment
    print_status "Activating conda environment: $CONDA_ENV_NAME"
    conda activate "$CONDA_ENV_NAME"
    
    if [[ "$CONDA_DEFAULT_ENV" == "$CONDA_ENV_NAME" ]]; then
        print_success "Successfully activated environment: $CONDA_DEFAULT_ENV"
    else
        print_error "Failed to activate conda environment"
        exit 1
    fi
    echo ""
    
    # Check Python and required packages
    print_status "Checking Python environment..."
    python --version
    
    # Optional: Check for required packages
    print_status "Checking required packages..."
    required_packages=("requests" "numpy" "concurrent.futures")
    for package in "${required_packages[@]}"; do
        if python -c "import $package" 2>/dev/null; then
            print_success "✓ $package is available"
        else
            print_warning "✗ $package may not be installed"
        fi
    done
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
    echo "  Edit CONDA_ENV_NAME in this script to match your conda environment"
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