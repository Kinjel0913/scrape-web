# Oracle Readiness Documentation Scraper

This project scrapes the Oracle SCM Readiness documentation website and exports all navigation menu items and page content to an Excel file.

## Setup Instructions

1. **Create a virtual environment (recommended)**:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Install Playwright browsers**:
   ```powershell
   playwright install chromium
   ```

## Running the Scraper

```powershell
python main.py
```

## Output

The scraper will create `oracle_readiness_export.xlsx` containing:
- Level1, Level2, Level3: Navigation hierarchy
- Title: Page title
- URL: Page URL
- Content: Full page content

## Features

- Recursive navigation tree traversal
- Automatic menu expansion
- Retry logic for failed pages
- Incremental progress saving
- Duplicate URL detection
- Robust error handling
- Progress logging
