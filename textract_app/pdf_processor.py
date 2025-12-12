from pdf2image import convert_from_path
from io import BytesIO

class PDFProcessor:
    """Handles PDF file operations and image conversion."""
    
    @staticmethod
    def pdf_to_images(pdf_path, dpi=300):
        print(f"Converting PDF to images: {pdf_path}")
        images = convert_from_path(pdf_path, dpi=dpi)
        print(f"Converted {len(images)} pages")
        return images

    @staticmethod
    def image_to_bytes(pil_image):
        buffer = BytesIO()
        pil_image.save(buffer, format='PNG')
        return buffer.getvalue()
