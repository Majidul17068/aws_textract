import os
from html import escape

class ReportGenerator:
    """Generates various output formats (TXT, HTML, Layout)."""

    def table_to_ascii(self, table):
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

    def table_to_html(self, table, css_class=""):
        table_data = table['data']
        max_row = table['max_row']
        max_col = table['max_col']
        
        skip_cells = set()
        class_attr = f' class="{css_class}"' if css_class else ''
        html = f'<table{class_attr}>\n'
        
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
                
                tag = 'th' if row == 1 and not css_class else 'td'
                html += f'    <{tag}{attrs}>{escape(cell_info["text"])}</{tag}>\n'
            html += '  </tr>\n'
        
        html += '</table>'
        return html

    def generate_full_html(self, results, source_file):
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
            {self.table_to_html(table)}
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

    def generate_layout_html(self, results, source_file):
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
                            {self.table_to_html(elem['content'], css_class="layout-table")}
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
