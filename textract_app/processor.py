import os
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from .pdf_processor import PDFProcessor
from .services import TextractService
from .parser import TextractParser
from .report_generator import ReportGenerator

class DocumentProcessor:
    """Orchestrates the entire document processing workflow."""
    
    def __init__(self, output_dir='output', workers=5):
        self.output_dir = output_dir
        self.workers = workers
        self.pdf_processor = PDFProcessor()
        self.textract_service = TextractService()
        self.parser = TextractParser()
        self.report_generator = ReportGenerator()
        
        os.makedirs(self.output_dir, exist_ok=True)

    def process_page(self, image_bytes, page_num):
        # Analyze with Textract
        response = self.textract_service.analyze_image(image_bytes, page_num)
        blocks = response.get('Blocks', [])
        
        # Parse results
        tables = self.parser.extract_table_data(blocks)
        non_table_text = self.parser.extract_non_table_text(blocks)
        lines_with_geometry = self.parser.extract_lines(blocks)
        
        return {
            'page_number': page_num,
            'response': response,
            'tables': tables,
            'non_table_text': non_table_text,
            'lines_with_geometry': lines_with_geometry
        }

    def process_document(self, pdf_path):
        # 1. Convert PDF to images
        images = self.pdf_processor.pdf_to_images(pdf_path)
        image_bytes_list = [
            (self.pdf_processor.image_to_bytes(img), i + 1) 
            for i, img in enumerate(images)
        ]
        
        # 2. Process pages concurrently
        results = []
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = {
                executor.submit(self.process_page, img_bytes, page_num): page_num
                for img_bytes, page_num in image_bytes_list
            }
            
            for future in as_completed(futures):
                page_num = futures[future]
                try:
                    result = future.result()
                    results.append(result)
                    print(f"✓ Page {page_num} completed")
                except Exception as e:
                    print(f"✗ Page {page_num} failed: {e}")
        
        results.sort(key=lambda x: x['page_number'])
        
        # 3. Generate combined output
        self._generate_outputs(results, pdf_path)
        
        return results

    def _generate_outputs(self, results, pdf_path):
        combined_json = {
            'source_file': pdf_path,
            'total_pages': len(results),
            'pages': []
        }
        
        combined_text = []
        
        for result in results:
            combined_json['pages'].append({
                'page_number': result['page_number'],
                'blocks': result['response']['Blocks']
            })
            
            combined_text.append(f"\n{'='*60}")
            combined_text.append(f"  PAGE {result['page_number']}")
            combined_text.append(f"{'='*60}\n")
            
            if result['non_table_text']:
                combined_text.append("TEXT CONTENT:")
                combined_text.append("-" * 40)
                combined_text.append('\n'.join(result['non_table_text']))
                combined_text.append('')
            
            if result['tables']:
                for i, table in enumerate(result['tables'], 1):
                    combined_text.append(f"\n[TABLE {i}]")
                    combined_text.append(self.report_generator.table_to_ascii(table))
                    combined_text.append('')
        
        base_name = os.path.splitext(os.path.basename(pdf_path))[0]
        
        # Save JSON
        json_path = os.path.join(self.output_dir, f'{base_name}_output.json')
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(combined_json, f, indent=2)
        print(f"\n✓ JSON saved: {json_path}")
        
        # Save Text
        text_path = os.path.join(self.output_dir, f'{base_name}_output.txt')
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(combined_text))
        print(f"✓ Text saved: {text_path}")
        
        # Save HTML
        html_path = os.path.join(self.output_dir, f'{base_name}_output.html')
        full_html = self.report_generator.generate_full_html(results, pdf_path)
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(full_html)
        print(f"✓ HTML saved: {html_path}")
        
        # Save Layout HTML
        layout_html_path = os.path.join(self.output_dir, f'{base_name}_layout.html')
        layout_html = self.report_generator.generate_layout_html(results, pdf_path)
        with open(layout_html_path, 'w', encoding='utf-8') as f:
            f.write(layout_html)
        print(f"✓ Layout HTML saved: {layout_html_path}")
