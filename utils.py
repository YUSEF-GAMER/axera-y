import os
import uuid
import logging
from werkzeug.utils import secure_filename
from PIL import Image

# Constants
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}
ALLOWED_PDF_EXTENSIONS = {'pdf'}

def allowed_file(filename, allowed_extensions):
    """Check if file extension is allowed"""
    if not filename or '.' not in filename:
        return False

    result = '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions
    logging.info(f"File check: {filename}, allowed: {result}")
    return result

def optimize_image(image_path, max_size=(800, 600), quality=85):
    """Optimize image size and quality"""
    try:
        with Image.open(image_path) as img:
            # Convert RGBA to RGB if needed
            if img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')

            # Resize if image is too large
            img.thumbnail(max_size, Image.Resampling.LANCZOS)

            # Save with optimization
            img.save(image_path, optimize=True, quality=quality)
            logging.info(f"Image optimized: {image_path}")

    except Exception as e:
        logging.error(f"Error optimizing image {image_path}: {e}")

def save_uploaded_file(file, upload_folder, allowed_extensions):
    """Save uploaded file to the specified folder with mobile device support"""
    if not file:
        logging.error("No file object provided")
        return None

    # Handle mobile uploads where filename might be empty or None
    filename = getattr(file, 'filename', None)
    if not filename or filename == '':
        # Generate filename based on content type for mobile uploads
        content_type = getattr(file, 'content_type', '')
        if 'image' in content_type:
            if 'jpeg' in content_type or 'jpg' in content_type:
                file_extension = 'jpg'
            elif 'png' in content_type:
                file_extension = 'png'
            elif 'gif' in content_type:
                file_extension = 'gif'
            else:
                file_extension = 'jpg'  # Default for images
        else:
            logging.error("Could not determine file type from mobile upload")
            return None
    else:
        # Check if file extension is allowed
        if '.' not in filename:
            logging.error("No file extension found")
            return None
        file_extension = filename.rsplit('.', 1)[-1].lower()
        if file_extension not in allowed_extensions:
            logging.error(f"File extension {file_extension} not allowed")
            return None

    # Create directory if it doesn't exist
    os.makedirs(upload_folder, exist_ok=True)

    # Generate unique filename
    unique_filename = str(uuid.uuid4().hex) + '.' + file_extension
    filepath = os.path.join(upload_folder, unique_filename)

    try:
        logging.info(f"Saving file to: {filepath}")
        logging.info(f"File object type: {type(file)}")
        logging.info(f"File stream available: {hasattr(file, 'stream')}")

        # Save the file with better error handling for mobile uploads
        if hasattr(file, 'save'):
            file.save(filepath)
        elif hasattr(file, 'stream'):
            # Handle stream-based uploads
            with open(filepath, 'wb') as f:
                file.stream.seek(0)  # Reset stream position
                f.write(file.stream.read())
        else:
            logging.error("File object doesn't have save method or stream attribute")
            return None

        # Verify file was saved and has content
        if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
            logging.info(f"File saved successfully: {filepath}, size: {os.path.getsize(filepath)} bytes")
            return filepath
        else:
            logging.error("File was not saved properly or is empty")
            if os.path.exists(filepath):
                os.remove(filepath)
            return None

    except Exception as e:
        logging.error(f"Error saving file: {e}")
        # Clean up any partially saved files
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except:
                pass
        return None

def get_academic_years():
    """Get list of academic years"""
    return [
        ('secondary_1', 'أولى ثانوي'),
        ('secondary_2', 'تانية ثانوي'),
        ('secondary_3', 'تالتة ثانوي'),
    ]

def get_subjects():
    """Get list of subjects"""
    return [
        ('math', 'رياضة'),
        ('physics', 'فيزيا'),
        ('chemistry', 'كيميا'),
        ('biology', 'أحياء'),
        ('arabic', 'عربي'),
        ('english', 'إنجليزي'),
        ('history', 'تاريخ'),
        ('geography', 'جغرافيا'),
        ('philosophy', 'فلسفة ومنطق'),
        ('psychology', 'علم نفس واجتماع'),
    ]

def get_curriculum_context(academic_year, subject=None):
    """Get curriculum context for AI responses from local files"""
    import os

    try:
        # Try to get from local files first
        curriculum_dir = os.path.join('static', 'curriculum')
        context_parts = []

        if subject:
            # Look for specific subject file
            filename = f"{academic_year}_{subject}.pdf"
            filepath = os.path.join(curriculum_dir, filename)

            if os.path.exists(filepath):
                # Extract content from PDF
                try:
                    from gemini_service import extract_pdf_content
                    content = extract_pdf_content(filepath)
                    if content:
                        context_parts.append(content)
                        logging.info(f"Loaded curriculum from local file: {filename}")
                except Exception as e:
                    logging.error(f"Error extracting PDF content from {filepath}: {e}")
        else:
            # Look for all files for this academic year
            if os.path.exists(curriculum_dir):
                for filename in os.listdir(curriculum_dir):
                    if filename.startswith(f"{academic_year}_") and filename.endswith('.pdf'):
                        filepath = os.path.join(curriculum_dir, filename)
                        try:
                            from gemini_service import extract_pdf_content
                            content = extract_pdf_content(filepath)
                            if content:
                                context_parts.append(content)
                                logging.info(f"Loaded curriculum from local file: {filename}")
                        except Exception as e:
                            logging.error(f"Error extracting PDF content from {filepath}: {e}")

        # If we found local content, use it
        if context_parts:
            return "\n\n".join(context_parts)

        # Fallback to database method
        from models import Curriculum
        query = Curriculum.query.filter_by(academic_year=academic_year, is_active=True)

        if subject:
            query = query.filter_by(subject=subject)

        curriculums = query.all()

        if curriculums:
            context = "\n\n".join([curr.content_text for curr in curriculums if curr.content_text])
            return context
        else:
            return f"المنهج المصري للسنة: {dict(get_academic_years()).get(academic_year, academic_year)}"

    except Exception as e:
        logging.error(f"Error getting curriculum context: {e}")
        return f"المنهج المصري للصف الدراسي: {dict(get_academic_years()).get(academic_year, academic_year)}"