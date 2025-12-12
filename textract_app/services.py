import boto3

class TextractService:
    """Handles interactions with AWS Textract."""
    
    def __init__(self):
        self.client = boto3.client('textract')

    def analyze_image(self, image_bytes, page_num):
        print(f"Processing page {page_num}...")
        try:
            response = self.client.analyze_document(
                Document={'Bytes': image_bytes},
                FeatureTypes=['TABLES']
            )
            return response
        except Exception as e:
            print(f"Error processing page {page_num}: {e}")
            raise
