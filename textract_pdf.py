import boto3
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pdf2image import convert_from_path
from io import BytesIO
from html import escape

textract_client = boto3.client('textract')


def pdf_to_images(pdf_path):
    print(f"Converting PDF to images: {pdf_path}")
    images = convert_from_path(pdf_path, dpi=300)
    print(f"Converted {len(images)} pages")
    return images


def image_to_bytes(pil_image):
    buffer = BytesIO()
    pil_image.save(buffer, format='PNG')
    return buffer.getvalue()


def get_text_from_block(block_id, blocks_map):
    block = blocks_map.get(block_id, {})
    text = ''
    if 'Text' in block:
        text = block['Text']
    elif 'Relationships' in block:
        for rel in block['Relationships']:
            if rel['Type'] == 'CHILD':
                for child_id in rel['Ids']:
                    text += get_text_from_block(child_id, blocks_map) + ' '
    return text.strip()


def extract_table_data_with_geometry(blocks):
    blocks_map = {block['Id']: block for block in blocks}
    tables = []
    
    for block in blocks:
        if block['BlockType'] != 'TABLE':
            continue
        
        table_data = {}
        max_row = 0
        max_col = 0
        
        geometry = block.get('Geometry', {}).get('BoundingBox', {})
        
        if 'Relationships' not in block:
            continue
            
        for rel in block['Relationships']:
            if rel['Type'] != 'CHILD':
                continue
            for cell_id in rel['Ids']:
                cell = blocks_map.get(cell_id, {})
                if cell.get('BlockType') != 'CELL':
                    continue
                    
                row_idx = cell.get('RowIndex', 1)
                col_idx = cell.get('ColumnIndex', 1)
                row_span = cell.get('RowSpan', 1)
                col_span = cell.get('ColumnSpan', 1)
                
                max_row = max(max_row, row_idx + row_span - 1)
                max_col = max(max_col, col_idx + col_span - 1)
                
                cell_text = ''
                if 'Relationships' in cell:
                    for cell_rel in cell['Relationships']:
                        if cell_rel['Type'] == 'CHILD':
                            for word_id in cell_rel['Ids']:
                                cell_text += get_text_from_block(word_id, blocks_map) + ' '
                
                table_data[(row_idx, col_idx)] = {
                    'text': cell_text.strip(),
                    'row_span': row_span,
                    'col_span': col_span
                }
        
        if table_data:
            tables.append({
                'data': table_data,
                'max_row': max_row,
                'max_col': max_col,
                'geometry': geometry
            })
    
    return tables


def extract_lines_with_geometry(blocks):
    blocks_map = {block['Id']: block for block in blocks}
    
    table_word_ids = set()
    for block in blocks:
        if block['BlockType'] == 'TABLE' and 'Relationships' in block:
            for rel in block['Relationships']:
                if rel['Type'] == 'CHILD':
                    for cell_id in rel['Ids']:
                        cell = blocks_map.get(cell_id, {})
                        if 'Relationships' in cell:
                            for cell_rel in cell['Relationships']:
                                if cell_rel['Type'] == 'CHILD':
                                    table_word_ids.update(cell_rel['Ids'])
    
    lines = []
    for block in blocks:
        if block['BlockType'] == 'LINE':
            is_table_line = False
            if 'Relationships' in block:
                line_word_ids = set()
                for rel in block['Relationships']:
                    if rel['Type'] == 'CHILD':
                        line_word_ids.update(rel['Ids'])
                if line_word_ids.issubset(table_word_ids):
                    is_table_line = True
            
            if not is_table_line:
                geometry = block.get('Geometry', {}).get('BoundingBox', {})
                lines.append({
                    'text': block.get('Text', ''),
                    'geometry': geometry
                })
    
    return lines


def table_to_ascii(table):
    table_data = table['data']
    max_row = table['max_row']
    max_col = table['max_col']
    
    col_widths = {}
    for col in range(1, max_col + 1):
        max_width = 3
        for row in range(1, max_row + 1):
            cell = table_data.get((row, col), {'text': ''})
            max_width = max(max_width, len(cell['text']))
        col_widths[col] = min(max_width, 40)
    
    def make_separator(char='-'):
        parts = []
        for col in range(1, max_col + 1):
            parts.append(char * (col_widths[col] + 2))
        return '+' + '+'.join(parts) + '+'
    
    def make_row(row_num):
        parts = []
        for col in range(1, max_col + 1):
            cell = table_data.get((row_num, col), {'text': ''})
            text = cell['text'][:col_widths[col]]
            parts.append(' ' + text.ljust(col_widths[col]) + ' ')
        return '|' + '|'.join(parts) + '|'
    
    lines = []
    lines.append(make_separator('='))
    
    for row in range(1, max_row + 1):
        lines.append(make_row(row))
        if row == 1:
            lines.append(make_separator('='))
        else:
            lines.append(make_separator('-'))
    
    return '\n'.join(lines)


def table_to_html(table):
    table_data = table['data']
    max_row = table['max_row']
    max_col = table['max_col']
    
    skip_cells = set()
    html = '<table>\n'
    
    for row in range(1, max_row + 1):
        html += '  <tr>\n'
        for col in range(1, max_col + 1):
            if (row, col) in skip_cells:
                continue
                
            cell_info = table_data.get((row, col), {'text': '', 'row_span': 1, 'col_span': 1})
            
            for r in range(row, row + cell_info.get('row_span', 1)):
                for c in range(col, col + cell_info.get('col_span', 1)):
                    if (r, c) != (row, col):
                        skip_cells.add((r, c))
            
            attrs = ''
            if cell_info.get('row_span', 1) > 1:
                attrs += f' rowspan="{cell_info["row_span"]}"'
            if cell_info.get('col_span', 1) > 1:
                attrs += f' colspan="{cell_info["col_span"]}"'
            
            tag = 'th' if row == 1 else 'td'
            html += f'    <{tag}{attrs}>{escape(cell_info["text"])}</{tag}>\n'
        html += '  </tr>\n'
    
    html += '</table>'
    return html


def layout_table_to_html(table):
    table_data = table['data']
    max_row = table['max_row']
    max_col = table['max_col']
    
    skip_cells = set()
    html = '<table class="layout-table">\n'
    
    for row in range(1, max_row + 1):
        html += '  <tr>\n'
        for col in range(1, max_col + 1):
            if (row, col) in skip_cells:
                continue
                
            cell_info = table_data.get((row, col), {'text': '', 'row_span': 1, 'col_span': 1})
            
            for r in range(row, row + cell_info.get('row_span', 1)):
                for c in range(col, col + cell_info.get('col_span', 1)):
                    if (r, c) != (row, col):
                        skip_cells.add((r, c))
            
            attrs = ''
            if cell_info.get('row_span', 1) > 1:
                attrs += f' rowspan="{cell_info["row_span"]}"'
            if cell_info.get('col_span', 1) > 1:
                attrs += f' colspan="{cell_info["col_span"]}"'
            
            tag = 'th' if row == 1 else 'td'
            html += f'    <{tag}{attrs}>{escape(cell_info["text"])}</{tag}>\n'
        html += '  </tr>\n'
    
    html += '</table>'
    return html


def extract_non_table_text(blocks):
    blocks_map = {block['Id']: block for block in blocks}
    
    table_word_ids = set()
    for block in blocks:
        if block['BlockType'] == 'TABLE' and 'Relationships' in block:
            for rel in block['Relationships']:
                if rel['Type'] == 'CHILD':
                    for cell_id in rel['Ids']:
                        cell = blocks_map.get(cell_id, {})
                        if 'Relationships' in cell:
                            for cell_rel in cell['Relationships']:
                                if cell_rel['Type'] == 'CHILD':
                                    table_word_ids.update(cell_rel['Ids'])
    
    text_lines = []
    for block in blocks:
        if block['BlockType'] == 'LINE':
            if 'Relationships' in block:
                line_word_ids = set()
                for rel in block['Relationships']:
                    if rel['Type'] == 'CHILD':
                        line_word_ids.update(rel['Ids'])
                
                if not line_word_ids.issubset(table_word_ids):
                    text_lines.append(block['Text'])
            else:
                text_lines.append(block['Text'])
    
    return text_lines


def analyze_image(image_bytes, page_num):
    print(f"Processing page {page_num}...")
    
    response = textract_client.analyze_document(
        Document={'Bytes': image_bytes},
        FeatureTypes=['TABLES']
    )
    
    blocks = response.get('Blocks', [])
    tables = extract_table_data_with_geometry(blocks)
    non_table_text = extract_non_table_text(blocks)
    lines_with_geometry = extract_lines_with_geometry(blocks)
    
    return {
        'page_number': page_num,
        'response': response,
        'tables': tables,
        'non_table_text': non_table_text,
        'lines_with_geometry': lines_with_geometry
    }


def generate_full_html(results, source_file):
    html = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Document Extraction - ''' + escape(os.path.basename(source_file)) + '''</title>
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }
        .header {
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }
        .header h1 { margin: 0 0 10px 0; font-size: 24px; }
        .header .meta { opacity: 0.8; font-size: 14px; }
        .page {
            background: white;
            border-radius: 10px;
            padding: 30px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .page-header {
            background: #e8f4f8;
            margin: -30px -30px 20px -30px;
            padding: 15px 30px;
            border-radius: 10px 10px 0 0;
            border-bottom: 3px solid #0077b6;
        }
        .page-header h2 {
            margin: 0;
            color: #0077b6;
            font-size: 18px;
        }
        .section { margin-bottom: 25px; }
        .section-title {
            font-size: 14px;
            font-weight: 600;
            color: #666;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 10px;
            padding-bottom: 5px;
            border-bottom: 2px solid #eee;
        }
        .text-content {
            background: #fafafa;
            padding: 15px;
            border-radius: 5px;
            border-left: 4px solid #0077b6;
        }
        .text-content p {
            margin: 0 0 8px 0;
            line-height: 1.6;
        }
        .text-content p:last-child { margin-bottom: 0; }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 10px 0;
            font-size: 14px;
        }
        th, td {
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }
        th {
            background: #0077b6;
            color: white;
            font-weight: 600;
        }
        tr:nth-child(even) { background: #f9f9f9; }
        tr:hover { background: #f0f7fa; }
        .table-label {
            display: inline-block;
            background: #28a745;
            color: white;
            padding: 3px 10px;
            border-radius: 3px;
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 10px;
        }
        .no-content {
            color: #999;
            font-style: italic;
        }
        .footer {
            text-align: center;
            padding: 20px;
            color: #999;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>📄 Document Extraction Results</h1>
        <div class="meta">Source: ''' + escape(source_file) + ''' | Pages: ''' + str(len(results)) + '''</div>
    </div>
'''
    
    for result in results:
        html += f'''
    <div class="page">
        <div class="page-header">
            <h2>📃 Page {result['page_number']}</h2>
        </div>
'''
        
        if result['non_table_text']:
            html += '''
        <div class="section">
            <div class="section-title">Text Content</div>
            <div class="text-content">
'''
            for line in result['non_table_text']:
                html += f'                <p>{escape(line)}</p>\n'
            html += '''            </div>
        </div>
'''
        
        if result['tables']:
            for i, table in enumerate(result['tables'], 1):
                html += f'''
        <div class="section">
            <span class="table-label">Table {i}</span>
            {table_to_html(table)}
        </div>
'''
        
        if not result['non_table_text'] and not result['tables']:
            html += '''
        <div class="section">
            <p class="no-content">No extractable content found on this page.</p>
        </div>
'''
        
        html += '''    </div>
'''
    
    html += '''
    <div class="footer">
        Generated by Amazon Textract PDF Processor
    </div>
</body>
</html>'''
    
    return html


def generate_layout_html(results, source_file):
    html = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PDF Layout - ''' + escape(os.path.basename(source_file)) + '''</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        
        * { box-sizing: border-box; margin: 0; padding: 0; }
        
        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: #1a1a2e;
            min-height: 100vh;
        }
        
        .toolbar {
            position: sticky;
            top: 0;
            background: linear-gradient(135deg, #0f0f1a 0%, #1a1a2e 100%);
            padding: 16px 24px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid #333;
            z-index: 100;
        }
        
        .toolbar-left {
            display: flex;
            align-items: center;
            gap: 12px;
        }
        
        .toolbar-icon {
            width: 32px;
            height: 32px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 16px;
        }
        
        .toolbar h1 {
            color: #fff;
            font-size: 16px;
            font-weight: 600;
        }
        
        .toolbar .meta {
            color: #888;
            font-size: 13px;
        }
        
        .pages-container {
            padding: 40px 20px;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 40px;
        }
        
        .page-wrapper {
            width: 100%;
            max-width: 850px;
        }
        
        .page-label {
            color: #667eea;
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 12px;
            padding-left: 4px;
        }
        
        .page-content {
            background: #fff;
            border-radius: 12px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        
        .content-flow {
            padding: 40px 50px;
        }
        
        .text-block {
            margin-bottom: 8px;
        }
        
        .text-line {
            color: #1a1a2e;
            font-size: 14px;
            line-height: 1.7;
            padding: 2px 0;
        }
        
        .text-line.indent-1 { padding-left: 30px; }
        .text-line.indent-2 { padding-left: 60px; }
        .text-line.indent-3 { padding-left: 90px; }
        
        .text-line.large {
            font-size: 18px;
            font-weight: 600;
            color: #0f0f1a;
            margin-top: 16px;
            margin-bottom: 8px;
        }
        
        .text-line.medium {
            font-size: 15px;
            font-weight: 500;
        }
        
        .gap-small { margin-bottom: 4px; }
        .gap-medium { margin-bottom: 16px; }
        .gap-large { margin-bottom: 32px; }
        
        .table-container {
            margin: 24px 0;
            overflow-x: auto;
        }
        
        .layout-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            overflow: hidden;
        }
        
        .layout-table th,
        .layout-table td {
            border: 1px solid #e0e0e0;
            padding: 12px 16px;
            text-align: left;
            vertical-align: top;
        }
        
        .layout-table th {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            font-weight: 600;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        
        .layout-table tr:nth-child(even) td {
            background: #f8f9ff;
        }
        
        .layout-table tr:hover td {
            background: #eef0ff;
        }
        
        .divider {
            height: 1px;
            background: linear-gradient(90deg, transparent, #ddd, transparent);
            margin: 24px 0;
        }
        
        .footer {
            text-align: center;
            padding: 30px;
            color: #666;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="toolbar">
        <div class="toolbar-left">
            <div class="toolbar-icon">📄</div>
            <div>
                <h1>''' + escape(os.path.basename(source_file)) + '''</h1>
                <div class="meta">''' + str(len(results)) + ''' pages extracted</div>
            </div>
        </div>
    </div>
    
    <div class="pages-container">
'''
    
    for result in results:
        html += f'''
        <div class="page-wrapper">
            <div class="page-label">Page {result['page_number']}</div>
            <div class="page-content">
                <div class="content-flow">
'''
        
        elements = []
        
        for line in result.get('lines_with_geometry', []):
            geom = line.get('geometry', {})
            y_pos = geom.get('Top', 0)
            height = geom.get('Height', 0.02)
            left = geom.get('Left', 0)
            elements.append({
                'type': 'text',
                'y': y_pos,
                'height': height,
                'left': left,
                'content': line['text']
            })
        
        for i, table in enumerate(result.get('tables', [])):
            geom = table.get('geometry', {})
            y_pos = geom.get('Top', 0)
            elements.append({
                'type': 'table',
                'y': y_pos,
                'content': table,
                'index': i + 1
            })
        
        elements.sort(key=lambda x: x['y'])
        
        prev_y = 0
        for elem in elements:
            gap = elem['y'] - prev_y
            
            if gap > 0.05:
                html += '                    <div class="gap-large"></div>\n'
            elif gap > 0.02:
                html += '                    <div class="gap-medium"></div>\n'
            
            if elem['type'] == 'text':
                height = elem.get('height', 0.02)
                left = elem.get('left', 0)
                
                size_class = ''
                if height > 0.025:
                    size_class = ' large'
                elif height > 0.018:
                    size_class = ' medium'
                
                indent_class = ''
                if left > 0.15:
                    indent_class = ' indent-3'
                elif left > 0.1:
                    indent_class = ' indent-2'
                elif left > 0.05:
                    indent_class = ' indent-1'
                
                html += f'                    <div class="text-line{size_class}{indent_class}">{escape(elem["content"])}</div>\n'
                prev_y = elem['y'] + height
            
            elif elem['type'] == 'table':
                html += f'''                    <div class="table-container">
                        {layout_table_to_html(elem['content'])}
                    </div>
'''
                table_height = elem['content'].get('geometry', {}).get('Height', 0.1)
                prev_y = elem['y'] + table_height
        
        html += '''                </div>
            </div>
        </div>
'''
    
    html += '''
    </div>
    
    <div class="footer">
        Generated by Amazon Textract PDF Processor
    </div>
</body>
</html>'''
    
    return html


def process_pdf(pdf_path, output_dir='output'):
    os.makedirs(output_dir, exist_ok=True)
    
    images = pdf_to_images(pdf_path)
    image_bytes_list = [(image_to_bytes(img), i + 1) for i, img in enumerate(images)]
    
    results = []
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(analyze_image, img_bytes, page_num): page_num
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
                combined_text.append(table_to_ascii(table))
                combined_text.append('')
    
    base_name = os.path.splitext(os.path.basename(pdf_path))[0]
    
    json_path = os.path.join(output_dir, f'{base_name}_output.json')
    text_path = os.path.join(output_dir, f'{base_name}_output.txt')
    html_path = os.path.join(output_dir, f'{base_name}_output.html')
    layout_html_path = os.path.join(output_dir, f'{base_name}_layout.html')
    
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(combined_json, f, indent=2)
    print(f"\n✓ JSON saved: {json_path}")
    
    with open(text_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(combined_text))
    print(f"✓ Text saved: {text_path}")
    
    full_html = generate_full_html(results, pdf_path)
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(full_html)
    print(f"✓ HTML saved: {html_path}")
    
    layout_html = generate_layout_html(results, pdf_path)
    with open(layout_html_path, 'w', encoding='utf-8') as f:
        f.write(layout_html)
    print(f"✓ Layout HTML saved: {layout_html_path}")
    
    return combined_json, '\n'.join(combined_text)


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python textract_pdf.py <pdf_file>")
        sys.exit(1)
    
    pdf_file = sys.argv[1]
    process_pdf(pdf_file)
