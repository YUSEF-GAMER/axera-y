#!/usr/bin/env python3
import os
import requests
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)

def test_image_upload():
    """Test image upload functionality"""
    
    # Create a simple test image
    from PIL import Image
    import io
    
    # Create a simple test image
    img = Image.new('RGB', (100, 100), color='red')
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='PNG')
    img_bytes.seek(0)
    
    # Test data
    test_data = {
        'question_type': 'image',
        'subject': 'math',
        'question_text': 'اختبار رفع صورة'
    }
    
    test_files = {
        'image': ('test.png', img_bytes, 'image/png')
    }
    
    try:
        response = requests.post(
            'http://localhost:5000/ask_question',
            data=test_data,
            files=test_files,
            allow_redirects=False
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Headers: {response.headers}")
        
        if response.status_code == 302:
            print("Redirect - likely successful")
        else:
            print(f"Response: {response.text[:500]}")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_image_upload()