"""
PDF Portfolio Extractor and Combiner

This script extracts all PDF files from an Adobe PDF Portfolio,
sorts them by date, and combines them into a single PDF file.
"""

import os
import re
import sys
from datetime import datetime
from pathlib import Path
import tempfile
import shutil

# We'll try multiple libraries as PDF portfolios can be tricky
try:
    import pikepdf
    HAS_PIKEPDF = True
except ImportError:
    HAS_PIKEPDF = False

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    from PyPDF2 import PdfReader, PdfWriter
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False


def extract_date_from_filename(filename):
    """
    Try to extract a date from the filename using various patterns.
    Returns a datetime object or None if no date found.
    """
    # Common date patterns to try
    patterns = [
        # 2024-01-15, 2024_01_15, 2024.01.15
        (r'(\d{4})[-_.](\d{2})[-_.](\d{2})', '%Y-%m-%d'),
        # 01-15-2024, 01_15_2024, 01.15.2024
        (r'(\d{2})[-_.](\d{2})[-_.](\d{4})', '%m-%d-%Y'),
        # 15-01-2024 (day first)
        (r'(\d{2})[-_.](\d{2})[-_.](\d{4})', '%d-%m-%Y'),
        # 20240115
        (r'(\d{8})', '%Y%m%d'),
        # Jan 15, 2024 or January 15, 2024
        (r'(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*(\d{1,2})(?:st|nd|rd|th)?,?\s*(\d{4})', None),
        # 15 Jan 2024
        (r'(\d{1,2})(?:st|nd|rd|th)?\s*(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*(\d{4})', None),
    ]
    
    for pattern, date_format in patterns:
        match = re.search(pattern, filename, re.IGNORECASE)
        if match:
            try:
                if date_format:
                    if date_format == '%Y%m%d':
                        date_str = match.group(1)
                    elif '%Y-%m-%d' in date_format or date_format == '%Y-%m-%d':
                        date_str = f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
                    else:
                        date_str = f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
                    return datetime.strptime(date_str, date_format)
                else:
                    # Handle month name patterns
                    groups = match.groups()
                    month_names = {
                        'jan': 1, 'january': 1, 'feb': 2, 'february': 2,
                        'mar': 3, 'march': 3, 'apr': 4, 'april': 4,
                        'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
                        'aug': 8, 'august': 8, 'sep': 9, 'september': 9,
                        'oct': 10, 'october': 10, 'nov': 11, 'november': 11,
                        'dec': 12, 'december': 12
                    }
                    if groups[0].lower() in month_names:
                        # Month Day Year format
                        month = month_names[groups[0].lower()]
                        day = int(groups[1])
                        year = int(groups[2])
                    else:
                        # Day Month Year format
                        day = int(groups[0])
                        month = month_names[groups[1].lower()]
                        year = int(groups[2])
                    return datetime(year, month, day)
            except (ValueError, KeyError):
                continue
    
    return None


def extract_with_pikepdf(portfolio_path, output_dir):
    """Extract embedded files using pikepdf."""
    extracted_files = []
    
    with pikepdf.open(portfolio_path) as pdf:
        # Check if this is a portfolio
        if '/Names' not in pdf.Root:
            print("No /Names in PDF root")
            return []
        
        names = pdf.Root.Names
        
        if '/EmbeddedFiles' not in names:
            print("No /EmbeddedFiles found")
            return []
        
        embedded_files = names.EmbeddedFiles
        
        # Get the names tree
        if '/Names' in embedded_files:
            names_array = embedded_files.Names
        elif '/Kids' in embedded_files:
            # Handle indirect references through Kids
            names_array = []
            def collect_names(node):
                if '/Names' in node:
                    names_array.extend(node.Names)
                if '/Kids' in node:
                    for kid in node.Kids:
                        collect_names(kid)
            collect_names(embedded_files)
        else:
            print("Could not find names array")
            return []
        
        # Process each embedded file
        i = 0
        while i < len(names_array):
            name = str(names_array[i])
            file_spec = names_array[i + 1]
            i += 2
            
            # Get the embedded file stream
            if '/EF' in file_spec:
                ef = file_spec.EF
                if '/F' in ef:
                    file_stream = ef.F
                elif '/UF' in ef:
                    file_stream = ef.UF
                else:
                    continue
                
                # Get the file data
                file_data = bytes(file_stream.get_stream_buffer())
                
                # Get modification date if available
                mod_date = None
                if '/Params' in file_stream:
                    params = file_stream.Params
                    if '/ModDate' in params:
                        mod_date = str(params.ModDate)
                
                # Also check file spec for dates
                if mod_date is None and '/ModDate' in file_spec:
                    mod_date = str(file_spec.ModDate)
                
                # Clean filename
                clean_name = name.replace('/', '_').replace('\\', '_')
                if not clean_name.lower().endswith('.pdf'):
                    clean_name += '.pdf'
                
                output_path = os.path.join(output_dir, clean_name)
                
                # Make sure filename is unique
                counter = 1
                base_name = output_path
                while os.path.exists(output_path):
                    name_part, ext = os.path.splitext(base_name)
                    output_path = f"{name_part}_{counter}{ext}"
                    counter += 1
                
                with open(output_path, 'wb') as f:
                    f.write(file_data)
                
                extracted_files.append({
                    'path': output_path,
                    'name': name,
                    'mod_date': mod_date
                })
                print(f"  Extracted: {clean_name}")
    
    return extracted_files


def extract_with_pymupdf(portfolio_path, output_dir):
    """Extract embedded files using PyMuPDF."""
    extracted_files = []
    
    doc = fitz.open(portfolio_path)
    
    # Get embedded files count
    count = doc.embfile_count()
    print(f"  Found {count} embedded files")
    
    for i in range(count):
        info = doc.embfile_info(i)
        name = info.get('name', f'file_{i}.pdf')
        
        # Get file data
        file_data = doc.embfile_get(i)
        
        # Clean filename
        clean_name = name.replace('/', '_').replace('\\', '_')
        if not clean_name.lower().endswith('.pdf'):
            clean_name += '.pdf'
        
        output_path = os.path.join(output_dir, clean_name)
        
        # Make sure filename is unique
        counter = 1
        base_name = output_path
        while os.path.exists(output_path):
            name_part, ext = os.path.splitext(base_name)
            output_path = f"{name_part}_{counter}{ext}"
            counter += 1
        
        with open(output_path, 'wb') as f:
            f.write(file_data)
        
        extracted_files.append({
            'path': output_path,
            'name': name,
            'mod_date': info.get('modDate'),
            'creation_date': info.get('creationDate')
        })
        print(f"  Extracted: {clean_name}")
    
    doc.close()
    return extracted_files


def get_file_date(file_info):
    """Get the best available date for sorting."""
    # Try to extract date from filename first
    filename = os.path.basename(file_info['path'])
    date = extract_date_from_filename(filename)
    if date:
        return date
    
    # Try modification date from metadata
    if file_info.get('mod_date'):
        try:
            # Parse PDF date format: D:YYYYMMDDHHmmSS
            date_str = file_info['mod_date']
            if date_str.startswith('D:'):
                date_str = date_str[2:]
            # Extract at least YYYYMMDD
            if len(date_str) >= 8:
                return datetime.strptime(date_str[:8], '%Y%m%d')
        except:
            pass
    
    # Try creation date
    if file_info.get('creation_date'):
        try:
            date_str = file_info['creation_date']
            if date_str.startswith('D:'):
                date_str = date_str[2:]
            if len(date_str) >= 8:
                return datetime.strptime(date_str[:8], '%Y%m%d')
        except:
            pass
    
    # Default to a very old date if nothing found
    return datetime(1900, 1, 1)


def combine_pdfs_pikepdf(pdf_files, output_path):
    """Combine PDFs using pikepdf."""
    output_pdf = pikepdf.Pdf.new()
    
    for pdf_file in pdf_files:
        try:
            with pikepdf.open(pdf_file['path']) as pdf:
                output_pdf.pages.extend(pdf.pages)
            print(f"  Added: {os.path.basename(pdf_file['path'])}")
        except Exception as e:
            print(f"  Error adding {pdf_file['path']}: {e}")
    
    output_pdf.save(output_path)
    output_pdf.close()


def combine_pdfs_pymupdf(pdf_files, output_path):
    """Combine PDFs using PyMuPDF."""
    output_pdf = fitz.open()
    
    for pdf_file in pdf_files:
        try:
            with fitz.open(pdf_file['path']) as pdf:
                output_pdf.insert_pdf(pdf)
            print(f"  Added: {os.path.basename(pdf_file['path'])}")
        except Exception as e:
            print(f"  Error adding {pdf_file['path']}: {e}")
    
    output_pdf.save(output_path)
    output_pdf.close()


def main():
    # Find the portfolio PDF
    script_dir = Path(__file__).parent
    
    # Look for portfolio PDF in current directory
    portfolio_path = None
    for file in script_dir.iterdir():
        if file.suffix.lower() == '.pdf' and file.name != 'combined_output.pdf':
            portfolio_path = file
            break
    
    if not portfolio_path:
        print("Error: No PDF file found in the script directory.")
        print("Please place your PDF portfolio in the same folder as this script.")
        sys.exit(1)
    
    print(f"Found portfolio: {portfolio_path.name}")
    print(f"Using libraries: pikepdf={HAS_PIKEPDF}, PyMuPDF={HAS_PYMUPDF}, PyPDF2={HAS_PYPDF2}")
    
    if not HAS_PIKEPDF and not HAS_PYMUPDF:
        print("\nError: Neither pikepdf nor PyMuPDF is installed.")
        print("Please install one of them:")
        print("  pip install pikepdf")
        print("  pip install PyMuPDF")
        sys.exit(1)
    
    # Create temp directory for extracted files
    temp_dir = tempfile.mkdtemp(prefix='pdf_portfolio_')
    print(f"\nExtracting files to: {temp_dir}")
    
    try:
        # Extract embedded files
        print("\nStep 1: Extracting embedded files...")
        extracted_files = []
        
        if HAS_PYMUPDF:
            print("  Trying PyMuPDF...")
            extracted_files = extract_with_pymupdf(str(portfolio_path), temp_dir)
        
        if not extracted_files and HAS_PIKEPDF:
            print("  Trying pikepdf...")
            extracted_files = extract_with_pikepdf(str(portfolio_path), temp_dir)
        
        if not extracted_files:
            print("\nError: Could not extract any files from the portfolio.")
            print("The PDF might not be a portfolio or uses an unsupported format.")
            sys.exit(1)
        
        print(f"\nExtracted {len(extracted_files)} files")
        
        # Sort by date
        print("\nStep 2: Sorting files by date...")
        for f in extracted_files:
            f['sort_date'] = get_file_date(f)
            print(f"  {os.path.basename(f['path'])}: {f['sort_date'].strftime('%Y-%m-%d') if f['sort_date'].year != 1900 else 'No date found'}")
        
        extracted_files.sort(key=lambda x: x['sort_date'])
        
        print("\nSorted order:")
        for i, f in enumerate(extracted_files, 1):
            print(f"  {i}. {os.path.basename(f['path'])} ({f['sort_date'].strftime('%Y-%m-%d') if f['sort_date'].year != 1900 else 'No date'})")
        
        # Combine PDFs
        print("\nStep 3: Combining PDFs...")
        output_path = script_dir / 'combined_output.pdf'
        
        if HAS_PYMUPDF:
            combine_pdfs_pymupdf(extracted_files, str(output_path))
        elif HAS_PIKEPDF:
            combine_pdfs_pikepdf(extracted_files, str(output_path))
        
        print(f"\n✓ Success! Combined PDF saved to: {output_path}")
        print(f"  Total files combined: {len(extracted_files)}")
        
    finally:
        # Cleanup temp directory
        print(f"\nCleaning up temporary files...")
        shutil.rmtree(temp_dir)
        print("Done!")


if __name__ == '__main__':
    main()
