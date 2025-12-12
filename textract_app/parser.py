class TextractParser:
    """Parses Textract responses into structured data."""

    def get_text_from_block(self, block_id, blocks_map):
        block = blocks_map.get(block_id, {})
        text = ''
        if 'Text' in block:
            text = block['Text']
        elif 'Relationships' in block:
            for rel in block['Relationships']:
                if rel['Type'] == 'CHILD':
                    for child_id in rel['Ids']:
                        text += self.get_text_from_block(child_id, blocks_map) + ' '
        return text.strip()

    def extract_table_data(self, blocks):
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
                                    cell_text += self.get_text_from_block(word_id, blocks_map) + ' '
                    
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

    def extract_lines(self, blocks):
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

    def extract_non_table_text(self, blocks):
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
