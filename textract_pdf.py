import sys
from textract_app.processor import DocumentProcessor

def process_pdf(pdf_path, output_dir='output'):
    """Main entry point wrapper for backward compatibility."""
    processor = DocumentProcessor(output_dir=output_dir)
    return processor.process_document(pdf_path)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python textract_pdf.py <pdf_file>")
        sys.exit(1)
    
    pdf_file = sys.argv[1]
    process_pdf(pdf_file)
