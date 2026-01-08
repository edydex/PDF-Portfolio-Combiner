# PDF Portfolio Combiner

Extracts and combines emails from PDF portfolio in chronological order. Vibe coded. Just download and run the EXE file.

## Download

👉 **[Download PortfolioExtractor.exe](../../releases/latest/download/PortfolioExtractor.exe)**

## What it does

Adobe PDF Portfolios are annoying - they bundle multiple PDFs together but you can't easily combine them into a single normal PDF. This tool:

1. **Extracts** all embedded PDFs from an Adobe PDF Portfolio
2. **Sorts** them by date (uses the portfolio metadata dates)
3. **Combines** them into a single, normal PDF file

## Usage

1. Download `PortfolioExtractor.exe`
2. Double-click to run
3. Select your PDF portfolio
4. Choose output location
5. Pick sort order (oldest first / newest first)
6. Click "Extract & Combine"
7. Done! ✨

## Screenshot

![PDF Portfolio Combiner](screenshot.png)

## Building from source

If you want to run from source or modify:

```bash
# Install dependencies
pip install pikepdf PyMuPDF

# Run the GUI
python portfolio_extractor_gui.py

# Build standalone EXE
pip install pyinstaller
python -m PyInstaller --onefile --windowed --name "PortfolioExtractor" portfolio_extractor_gui.py
```

## Requirements (for source)

- Python 3.10+
- pikepdf
- PyMuPDF

## License

MIT - do whatever you want with it
