#!/usr/bin/env python3
"""Test image upload manually"""

import os
from werkzeug.datastructures import FileStorage
import io
from PIL import Image

# Import the app modules
from app import app, db
from models import User
from utils import save_uploaded_file, ALLOWED_IMAGE_EXTENSIONS

def test_file_save():
    """Test file saving function"""
    with app.app_context():
        # Create a test image
        img = Image.new('RGB', (100, 100), color='blue')
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        
        # Create a FileStorage object
        file_storage = FileStorage(
            stream=img_bytes,
            filename='test_image.png',
            content_type='image/png'
        )
        
        # Test save
        upload_folder = 'static/uploads/questions'
        os.makedirs(upload_folder, exist_ok=True)
        
        result = save_uploaded_file(file_storage, upload_folder, ALLOWED_IMAGE_EXTENSIONS)
        print(f"File save result: {result}")
        
        if result and os.path.exists(result):
            print(f"File exists: {result}")
            print(f"File size: {os.path.getsize(result)} bytes")
        else:
            print("File save failed")

if __name__ == "__main__":
    test_file_save()