# AWS Textract PDF Processor

Extract text and tables from PDF documents using Amazon Textract with concurrent processing.
<img width="1024" height="1024" alt="Gemini_Generated_Image_5hs23n5hs23n5hs2" src="https://github.com/user-attachments/assets/74177970-c44b-4d0e-b8bb-0ed1daf58b2c" />

## Features

- **PDF to Image Conversion** - Converts each PDF page to high-quality PNG (300 DPI)
- **Concurrent Processing** - Processes multiple pages in parallel using ThreadPoolExecutor
- **Table Detection** - Automatically detects and extracts tables with row/column structure
- **Multiple Output Formats**:
  - JSON - Full Textract response with all blocks
  - TXT - Plain text with ASCII-formatted tables
  - HTML - Structured document with styled tables

  - Layout HTML - PDF-like visual representation

## Requirements

- Python 3.8+
- AWS credentials configured
- Poppler (for PDF conversion)

## Installation

### 1. Install Poppler

```bash
# macOS
brew install poppler

# Ubuntu/Debian
sudo apt-get install poppler-utils

# Windows
# Download from: https://github.com/oschwartz10612/poppler-windows/releases
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure AWS Credentials

```bash
aws configure
```

Or set environment variables:

```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-east-1
```

## Usage

```bash
python textract_pdf.py <pdf_file>
```

### Example

```bash
python textract_pdf.py document.pdf
```

## Output Files

All output files are saved to the `output/` directory:

| File | Description |
|------|-------------|
| `{name}_output.json` | Complete Textract response with all blocks and geometry data |
| `{name}_output.txt` | Extracted text with ASCII-formatted tables |
| `{name}_output.html` | Structured HTML with styled text sections and tables |
| `{name}_layout.html` | PDF-like visual layout with positioned elements |

## Output Examples

### TXT Output

```
============================================================
  PAGE 1
============================================================

TEXT CONTENT:
----------------------------------------
Patient Name: John Doe
Date of Birth: 01/01/1990

[TABLE 1]
+====================+============+=======+
| Medication         | Dose       | Route |
+====================+============+=======+
| Aspirin            | 100mg      | Oral  |
+--------------------+------------+-------+
| Metformin          | 500mg      | Oral  |
+--------------------+------------+-------+
```

### Layout HTML

The layout HTML provides a visual representation similar to the original PDF, with:
- Text positioned based on document coordinates
- Tables rendered at correct positions
- Font sizes derived from text height
- Dark theme PDF viewer style

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────────────────────┐
│             │     │                  │     │   ThreadPoolExecutor            │
│  PDF File   │────▶│  pdf2image       │────▶│   (max_workers=5)               │
│             │     │  (Convert pages) │     │                                 │
└─────────────┘     └──────────────────┘     │  ┌─────┐ ┌─────┐ ┌─────┐        │
                                             │  │Pg 1 │ │Pg 2 │ │Pg 3 │ ...    │
                                             │  └──┬──┘ └──┬──┘ └──┬──┘        │
                                             └────┼───────┼───────┼────────────┘
                                                  │       │       │
                                                  ▼       ▼       ▼
                                             ┌────────────────────────┐
                                             │   Amazon Textract      │
                                             │   analyze_document()   │
                                             └───────────┬────────────┘
                                                         │
                                                         ▼
                                             ┌────────────────────────┐
                                             │   Combine & Format     │
                                             │   (JSON, TXT, HTML)    │
                                             └────────────────────────┘
```

## API Reference

### Main Function

```python
process_pdf(pdf_path, output_dir='output')
```

**Parameters:**
- `pdf_path` - Path to the PDF file
- `output_dir` - Directory for output files (default: 'output')

**Returns:**
- Tuple of (combined_json, combined_text)

## Cost Considerations

Amazon Textract pricing:
- `analyze_document` with TABLES feature is charged per page
- Consider using `detect_document_text` for text-only extraction (cheaper)

## License

MIT

