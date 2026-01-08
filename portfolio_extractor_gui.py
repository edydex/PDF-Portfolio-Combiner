"""
PDF Portfolio Extractor and Combiner - GUI Version

Extracts all PDF files from an Adobe PDF Portfolio,
sorts them by date metadata, and combines them into a single PDF file.
"""

import os
import re
import sys
import threading
from datetime import datetime
from pathlib import Path
import tempfile
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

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


class PortfolioExtractorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Portfolio Extractor")
        self.root.geometry("800x600")
        self.root.minsize(600, 400)
        
        # Variables
        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar()
        self.sort_order = tk.StringVar(value="ascending")
        self.extracted_files = []
        
        self.setup_ui()
        self.check_dependencies()
        
    def setup_ui(self):
        # Main frame with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Input file selection
        input_frame = ttk.LabelFrame(main_frame, text="Input Portfolio", padding="5")
        input_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Entry(input_frame, textvariable=self.input_file, width=70).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(input_frame, text="Browse...", command=self.browse_input).pack(side=tk.RIGHT)
        
        # Output file selection
        output_frame = ttk.LabelFrame(main_frame, text="Output PDF", padding="5")
        output_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Entry(output_frame, textvariable=self.output_file, width=70).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(output_frame, text="Browse...", command=self.browse_output).pack(side=tk.RIGHT)
        
        # Options frame
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding="5")
        options_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(options_frame, text="Sort Order:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(options_frame, text="Oldest First (Ascending)", variable=self.sort_order, value="ascending").pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(options_frame, text="Newest First (Descending)", variable=self.sort_order, value="descending").pack(side=tk.LEFT)
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(0, 10))
        
        # Status label
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(main_frame, textvariable=self.status_var, font=('Segoe UI', 9, 'bold')).pack(anchor=tk.W)
        
        # Log output
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 10))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, state=tk.DISABLED, font=('Consolas', 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X)
        
        self.extract_btn = ttk.Button(button_frame, text="Extract & Combine", command=self.start_extraction, style='Accent.TButton')
        self.extract_btn.pack(side=tk.RIGHT, padx=(5, 0))
        
        ttk.Button(button_frame, text="Clear Log", command=self.clear_log).pack(side=tk.RIGHT)
        
    def check_dependencies(self):
        if not HAS_PIKEPDF and not HAS_PYMUPDF:
            self.log("ERROR: Required libraries not installed!")
            self.log("Please run: pip install pikepdf PyMuPDF")
            self.extract_btn.config(state=tk.DISABLED)
        else:
            libs = []
            if HAS_PIKEPDF:
                libs.append("pikepdf")
            if HAS_PYMUPDF:
                libs.append("PyMuPDF")
            self.log(f"Available libraries: {', '.join(libs)}")
            
    def log(self, message):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
        self.root.update_idletasks()
        
    def clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        
    def browse_input(self):
        filename = filedialog.askopenfilename(
            title="Select PDF Portfolio",
            filetypes=[("PDF Files", "*.pdf"), ("All Files", "*.*")]
        )
        if filename:
            self.input_file.set(filename)
            # Auto-set output filename
            base = os.path.splitext(filename)[0]
            self.output_file.set(f"{base}_combined.pdf")
            
    def browse_output(self):
        filename = filedialog.asksaveasfilename(
            title="Save Combined PDF As",
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")]
        )
        if filename:
            self.output_file.set(filename)
            
    def start_extraction(self):
        if not self.input_file.get():
            messagebox.showerror("Error", "Please select an input PDF portfolio.")
            return
        if not self.output_file.get():
            messagebox.showerror("Error", "Please specify an output file.")
            return
        if not os.path.exists(self.input_file.get()):
            messagebox.showerror("Error", "Input file does not exist.")
            return
            
        # Disable button during processing
        self.extract_btn.config(state=tk.DISABLED)
        self.progress_var.set(0)
        
        # Run in thread to keep UI responsive
        thread = threading.Thread(target=self.do_extraction)
        thread.daemon = True
        thread.start()
        
    def do_extraction(self):
        try:
            self.status_var.set("Extracting files...")
            self.log(f"\n{'='*50}")
            self.log(f"Processing: {os.path.basename(self.input_file.get())}")
            self.log(f"{'='*50}\n")
            
            # Create temp directory
            temp_dir = tempfile.mkdtemp(prefix='pdf_portfolio_')
            self.log(f"Temp directory: {temp_dir}")
            
            try:
                # Extract files
                self.log("\n[Step 1/3] Extracting embedded files...")
                self.progress_var.set(10)
                
                extracted_files = self.extract_with_pikepdf(self.input_file.get(), temp_dir)
                
                if not extracted_files:
                    self.log("ERROR: Could not extract any files from the portfolio.")
                    self.status_var.set("Extraction failed")
                    return
                    
                self.log(f"\nExtracted {len(extracted_files)} files")
                self.progress_var.set(40)
                
                # Sort files
                self.log("\n[Step 2/3] Sorting files by date...")
                reverse_sort = self.sort_order.get() == "descending"
                
                # Sort by the date we extracted
                extracted_files.sort(key=lambda x: x.get('sort_date', datetime(1900, 1, 1)), reverse=reverse_sort)
                
                self.log(f"\nSorted order ({'newest first' if reverse_sort else 'oldest first'}):")
                for i, f in enumerate(extracted_files, 1):
                    date_str = f.get('sort_date', datetime(1900, 1, 1)).strftime('%m/%d/%Y %I:%M %p') if f.get('sort_date') else 'No date'
                    self.log(f"  {i:3d}. [{date_str}] {f['display_name'][:50]}")
                
                self.progress_var.set(60)
                
                # Combine PDFs
                self.log("\n[Step 3/3] Combining PDFs...")
                self.combine_pdfs(extracted_files, self.output_file.get())
                
                self.progress_var.set(100)
                self.status_var.set("Complete!")
                self.log(f"\n{'='*50}")
                self.log(f"SUCCESS! Combined PDF saved to:")
                self.log(f"  {self.output_file.get()}")
                self.log(f"  Total files combined: {len(extracted_files)}")
                self.log(f"{'='*50}")
                
                messagebox.showinfo("Success", f"Successfully combined {len(extracted_files)} files!\n\nOutput: {self.output_file.get()}")
                
            finally:
                # Cleanup
                self.log("\nCleaning up temporary files...")
                shutil.rmtree(temp_dir)
                
        except Exception as e:
            self.log(f"\nERROR: {str(e)}")
            self.status_var.set("Error occurred")
            messagebox.showerror("Error", str(e))
            
        finally:
            self.root.after(0, lambda: self.extract_btn.config(state=tk.NORMAL))
            
    def extract_with_pikepdf(self, portfolio_path, output_dir):
        """Extract embedded files using pikepdf, getting date from Collection schema."""
        extracted_files = []
        
        with pikepdf.open(portfolio_path) as pdf:
            # Check for Collection (Portfolio) structure
            if '/Collection' in pdf.Root:
                self.log("  Found PDF Portfolio/Collection structure")
                collection = pdf.Root.Collection
                
                # Get the schema to understand field mappings
                schema = {}
                if '/Schema' in collection:
                    for key, value in collection.Schema.items():
                        field_name = str(key)
                        if '/N' in value:
                            schema[field_name] = str(value.N)
                        else:
                            schema[field_name] = field_name
                    self.log(f"  Schema fields: {schema}")
            
            # Check if this has embedded files
            if '/Names' not in pdf.Root:
                self.log("  No /Names in PDF root")
                return []
            
            names = pdf.Root.Names
            
            if '/EmbeddedFiles' not in names:
                self.log("  No /EmbeddedFiles found")
                return []
            
            embedded_files = names.EmbeddedFiles
            
            # Get the names tree (handle both direct and indirect structures)
            names_array = []
            if '/Names' in embedded_files:
                names_array = list(embedded_files.Names)
            elif '/Kids' in embedded_files:
                def collect_names(node):
                    if '/Names' in node:
                        names_array.extend(list(node.Names))
                    if '/Kids' in node:
                        for kid in node.Kids:
                            collect_names(kid)
                collect_names(embedded_files)
            
            if not names_array:
                self.log("  Could not find names array")
                return []
            
            self.log(f"  Found {len(names_array)//2} embedded files")
            
            # Process each embedded file
            i = 0
            while i < len(names_array):
                name = str(names_array[i])
                file_spec = names_array[i + 1]
                i += 2
                
                # Get the embedded file stream
                if '/EF' not in file_spec:
                    continue
                    
                ef = file_spec.EF
                if '/F' in ef:
                    file_stream = ef.F
                elif '/UF' in ef:
                    file_stream = ef.UF
                else:
                    continue
                
                # Get the file data
                file_data = bytes(file_stream.get_stream_buffer())
                
                # Extract date from Collection Item (CI) - this is the portfolio date column
                file_date = None
                if '/CI' in file_spec:
                    ci = file_spec.CI
                    # Try common date field names
                    for date_key in ['/ModDate', '/Date', '/CreationDate', '/D']:
                        if date_key in ci:
                            date_val = ci[date_key]
                            file_date = self.parse_pdf_date(date_val)
                            if file_date:
                                break
                    
                    # If no date found, try all fields in CI
                    if not file_date:
                        for key, val in ci.items():
                            parsed = self.parse_pdf_date(val)
                            if parsed:
                                file_date = parsed
                                break
                
                # Fallback to file stream params
                if not file_date and '/Params' in file_stream:
                    params = file_stream.Params
                    if '/ModDate' in params:
                        file_date = self.parse_pdf_date(params.ModDate)
                    elif '/CreationDate' in params:
                        file_date = self.parse_pdf_date(params.CreationDate)
                
                # Fallback to file spec dates
                if not file_date:
                    if '/ModDate' in file_spec:
                        file_date = self.parse_pdf_date(file_spec.ModDate)
                    elif '/CreationDate' in file_spec:
                        file_date = self.parse_pdf_date(file_spec.CreationDate)
                
                # Get display name
                display_name = name
                if '/UF' in file_spec:
                    display_name = str(file_spec.UF)
                elif '/F' in file_spec:
                    display_name = str(file_spec.F)
                
                # Clean filename for saving
                clean_name = name.replace('/', '_').replace('\\', '_').replace(':', '_')
                if not clean_name.lower().endswith('.pdf'):
                    clean_name += '.pdf'
                
                output_path = os.path.join(output_dir, clean_name)
                
                # Make unique filename
                counter = 1
                base_path = output_path
                while os.path.exists(output_path):
                    name_part, ext = os.path.splitext(base_path)
                    output_path = f"{name_part}_{counter}{ext}"
                    counter += 1
                
                with open(output_path, 'wb') as f:
                    f.write(file_data)
                
                extracted_files.append({
                    'path': output_path,
                    'name': name,
                    'display_name': display_name,
                    'sort_date': file_date
                })
                
                date_str = file_date.strftime('%m/%d/%Y %I:%M %p') if file_date else 'No date'
                self.log(f"    Extracted: {display_name[:40]}... [{date_str}]")
        
        return extracted_files
    
    def parse_pdf_date(self, date_val):
        """Parse various PDF date formats."""
        if date_val is None:
            return None
            
        try:
            date_str = str(date_val)
            
            # Handle PDF date format: D:YYYYMMDDHHmmSS+TZ
            if date_str.startswith('D:'):
                date_str = date_str[2:]
                # Remove timezone if present
                for tz_sep in ['+', '-', 'Z']:
                    if tz_sep in date_str:
                        date_str = date_str.split(tz_sep)[0]
                
                # Try parsing different lengths
                formats = [
                    ('%Y%m%d%H%M%S', 14),
                    ('%Y%m%d%H%M', 12),
                    ('%Y%m%d%H', 10),
                    ('%Y%m%d', 8),
                ]
                for fmt, length in formats:
                    if len(date_str) >= length:
                        try:
                            return datetime.strptime(date_str[:length], fmt)
                        except:
                            continue
            
            # Try ISO format
            try:
                return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            except:
                pass
            
            # Try common formats
            common_formats = [
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%dT%H:%M:%S',
                '%m/%d/%Y %H:%M:%S',
                '%m/%d/%Y %I:%M:%S %p',
                '%Y%m%d%H%M%S',
            ]
            for fmt in common_formats:
                try:
                    return datetime.strptime(date_str, fmt)
                except:
                    continue
                    
        except Exception:
            pass
        
        return None
    
    def combine_pdfs(self, pdf_files, output_path):
        """Combine PDFs using pikepdf."""
        output_pdf = pikepdf.Pdf.new()
        
        for idx, pdf_file in enumerate(pdf_files):
            try:
                with pikepdf.open(pdf_file['path']) as pdf:
                    output_pdf.pages.extend(pdf.pages)
                
                # Update progress
                progress = 60 + (40 * (idx + 1) / len(pdf_files))
                self.progress_var.set(progress)
                
            except Exception as e:
                self.log(f"  Warning: Error adding {pdf_file['display_name']}: {e}")
        
        output_pdf.save(output_path)
        output_pdf.close()


def main():
    root = tk.Tk()
    
    # Try to set a nicer theme
    try:
        root.tk.call('source', 'azure.tcl')
        root.tk.call('set_theme', 'light')
    except:
        pass
    
    # Style configuration
    style = ttk.Style()
    try:
        style.theme_use('vista')  # Windows native look
    except:
        pass
    
    app = PortfolioExtractorApp(root)
    
    # Center window on screen
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'+{x}+{y}')
    
    root.mainloop()


if __name__ == '__main__':
    main()
