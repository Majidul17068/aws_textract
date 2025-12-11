import boto3
import json
textract_client = boto3.client('textract')

with open('test.png', 'rb') as img:
      image_bytes = img.read()
         
response = textract_client.detect_document_text(
    Document={
        'Bytes': image_bytes
    }
)
print("=== JSON Output ===")
print(json.dumps(response, indent=4))

print("\n=== Text Output ===")
for item in response['Blocks']:
    if item['BlockType'] == 'LINE':
        print(item['Text'])


