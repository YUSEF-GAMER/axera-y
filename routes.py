import os
import logging
from flask import render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.utils import secure_filename
from app import app, db
from models import User, Question, ChatSession, ChatMessage, Curriculum
from utils import (save_uploaded_file, get_curriculum_context, get_academic_years, 
                  get_subjects, ALLOWED_IMAGE_EXTENSIONS, ALLOWED_PDF_EXTENSIONS)
from gemini_service import analyze_question_image, chat_with_ai, extract_pdf_content, summarize_curriculum_content

@app.route('/')
def index():
    """Landing page"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        academic_year = request.form.get('academic_year')
        agree_to_terms = request.form.get('agree_to_terms')
        
        # Validation
        if not all([username, email, password, academic_year]):
            flash('يرجى ملء جميع الحقول المطلوبة', 'error')
            return render_template('register.html', academic_years=get_academic_years())
        
        if not agree_to_terms:
            flash('يجب الموافقة على شروط الخدمة وسياسة الخصوصية', 'error')
            return render_template('register.html', academic_years=get_academic_years())
        
        # Check if user exists
        if User.query.filter_by(username=username).first():
            flash('اسم المستخدم موجود بالفعل', 'error')
            return render_template('register.html', academic_years=get_academic_years())
        
        if User.query.filter_by(email=email).first():
            flash('البريد الإلكتروني مستخدم بالفعل', 'error')
            return render_template('register.html', academic_years=get_academic_years())
        
        # Create new user
        user = User()
        user.username = username
        user.email = email
        user.academic_year = academic_year
        user.set_password(password)
        
        try:
            db.session.add(user)
            db.session.commit()
            flash('تم إنشاء الحساب بنجاح! يمكنك الآن تسجيل الدخول', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            logging.error(f"Registration error: {e}")
            flash('حدث خطأ في إنشاء الحساب', 'error')
    
    return render_template('register.html', academic_years=get_academic_years())

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not all([username, password]):
            flash('يرجى إدخال اسم المستخدم وكلمة المرور', 'error')
            return render_template('login.html')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['academic_year'] = user.academic_year
            session['is_admin'] = user.is_admin
            session['coins'] = user.coins
            flash(f'مرحباً بك، {user.username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('اسم المستخدم أو كلمة المرور غير صحيحة', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    flash('تم تسجيل الخروج بنجاح', 'success')
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    """User dashboard"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    
    # Get recent questions
    recent_questions = Question.query.filter_by(user_id=user.id).order_by(Question.created_at.desc()).limit(5).all()
    
    # Get active chat sessions
    active_chats = ChatSession.query.filter_by(user_id=user.id, is_active=True).order_by(ChatSession.created_at.desc()).limit(3).all()
    
    return render_template('dashboard.html', user=user, recent_questions=recent_questions, active_chats=active_chats, get_academic_years=get_academic_years)

@app.route('/ask_question', methods=['GET', 'POST'])
def ask_question():
    """Ask a question (text or image)"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            question_type = request.form.get('question_type')
            question_text = request.form.get('question_text')
            subject = request.form.get('subject')
            
            logging.info(f"Form data received - Type: {question_type}, Subject: {subject}")
        except Exception as e:
            logging.error(f"Error parsing form data: {e}")
            flash('حدث خطأ في معالجة البيانات', 'error')
            return render_template('ask_question.html', user=user, subjects=get_subjects())
        
        if question_type == 'image':
            # Check if user has coins for image questions
            if not user.can_ask_image_question():
                flash('ليس لديك عملات كافية لطرح سؤال بالصورة', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
            
            # Handle image upload
            logging.info(f"Processing image question. Form files: {list(request.files.keys())}")
            logging.info(f"Request method: {request.method}")
            logging.info(f"Content type: {request.content_type}")
            
            if 'image' not in request.files:
                logging.error("No 'image' field in request.files")
                flash('يرجى اختيار صورة', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
            
            image_file = request.files['image']
            logging.info(f"Image file object: {image_file}")
            logging.info(f"Image filename: {getattr(image_file, 'filename', 'No filename')}")
            logging.info(f"Image content_type: {getattr(image_file, 'content_type', 'No content type')}")
            logging.info(f"Image content_length: {getattr(image_file, 'content_length', 'No content length')}")
            
            # Better validation for mobile uploads
            is_valid_file = False
            if image_file and hasattr(image_file, 'filename'):
                # Check if we have a filename or content
                if (image_file.filename and image_file.filename != '') or \
                   (hasattr(image_file, 'content_type') and 'image' in str(image_file.content_type)):
                    is_valid_file = True
            
            if not is_valid_file:
                logging.error("No valid image file found")
                flash('يرجى اختيار صورة صالحة', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
            
            logging.info(f"Received image file: {image_file.filename}, Content-Type: {image_file.content_type}")
            logging.info(f"Image file stream: {type(image_file.stream)}")
            
            # Save image
            upload_folder = os.path.join('static', 'uploads', 'questions')
            # Create directory if it doesn't exist
            os.makedirs(upload_folder, exist_ok=True)
            logging.info(f"Upload folder: {upload_folder}, exists: {os.path.exists(upload_folder)}")
            
            image_path = save_uploaded_file(image_file, upload_folder, ALLOWED_IMAGE_EXTENSIONS)
            logging.info(f"Save result: {image_path}")
            
            if not image_path:
                logging.error("save_uploaded_file returned None/False")
                flash('فشل في رفع الصورة. يرجى التأكد من صيغة الملف', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
            
            # Verify file was saved correctly
            if not os.path.exists(image_path):
                flash('فشل في حفظ الصورة. يرجى المحاولة مرة أخرى', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
            
            # Get curriculum context
            curriculum_context = get_curriculum_context(user.academic_year, subject)
            
            # Analyze image with AI
            try:
                logging.info(f"Starting image analysis for: {image_path}")
                logging.info(f"File exists: {os.path.exists(image_path)}")
                if os.path.exists(image_path):
                    logging.info(f"File size: {os.path.getsize(image_path)} bytes")
                ai_response = analyze_question_image(image_path, curriculum_context, user.academic_year, subject)
                logging.info("Image analysis completed successfully")
                
                # Save question to database
                question = Question()
                question.user_id = user.id
                question.question_type = 'image'
                question.question_text = question_text or "سؤال من صورة"
                question.image_path = image_path
                question.ai_response = ai_response
                question.academic_year = user.academic_year
                question.subject = subject
                question.coins_used = 1
                
                # Deduct coin
                user.deduct_coin()
                session['coins'] = user.coins  # Update session
                
                db.session.add(question)
                db.session.commit()
                
                flash('تم تحليل الصورة وإرسال الإجابة!', 'success')
                logging.info(f"Question saved with ID: {question.id}")
                logging.info(f"Redirecting to question {question.id}")
                return redirect(url_for('view_question', question_id=question.id))
                
            except Exception as e:
                logging.error(f"Error processing image question: {e}")
                # Clean up uploaded file if error occurs
                if image_path and os.path.exists(image_path):
                    try:
                        os.remove(image_path)
                    except:
                        pass
                flash('حدث خطأ في تحليل الصورة. يرجى المحاولة مرة أخرى', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
        
        elif question_type == 'text':
            if not question_text:
                flash('يرجى كتابة السؤال', 'error')
                return render_template('ask_question.html', user=user, subjects=get_subjects())
            
            # Get curriculum context
            curriculum_context = get_curriculum_context(user.academic_year, subject)
            
            # Get AI response for text question
            try:
                ai_response = chat_with_ai(question_text, [], curriculum_context, user.academic_year, subject)
                
                # Save question to database
                question = Question()
                question.user_id = user.id
                question.question_type = 'text'
                question.question_text = question_text
                question.ai_response = ai_response
                question.academic_year = user.academic_year
                question.subject = subject
                question.coins_used = 0
                
                db.session.add(question)
                db.session.commit()
                
                flash('تم الإجابة على سؤالك!', 'success')
                return redirect(url_for('view_question', question_id=question.id))
                
            except Exception as e:
                logging.error(f"Error processing text question: {e}")
                flash('حدث خطأ في معالجة السؤال', 'error')
    
    return render_template('ask_question.html', user=user, subjects=get_subjects())

@app.route('/question/<int:question_id>')
def view_question(question_id):
    """View a specific question and its answer"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    question = Question.query.get_or_404(question_id)
    
    # Check if user owns this question
    if question.user_id != session.get('user_id'):
        flash('غير مصرح لك بعرض هذا السؤال', 'error')
        return redirect(url_for('dashboard'))
    
    return render_template('question_detail.html', question=question)

@app.route('/question_detail/<int:question_id>')
def question_detail(question_id):
    """View a specific question and its answer - alternative route"""
    return view_question(question_id)

@app.route('/chat/<int:question_id>')
def chat(question_id):
    """Start or continue chat about a specific question"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    question = Question.query.get_or_404(question_id)
    
    # Check if user owns this question
    if question.user_id != user.id:
        flash('غير مصرح لك بالدردشة حول هذا السؤال', 'error')
        return redirect(url_for('dashboard'))
    
    # Get or create chat session
    chat_session = ChatSession.query.filter_by(user_id=user.id, question_id=question_id, is_active=True).first()
    
    if not chat_session:
        chat_session = ChatSession()
        chat_session.user_id = user.id
        chat_session.question_id = question_id
        chat_session.session_name = f"مناقشة: {question.question_text[:50]}..." if question.question_text else f"مناقشة السؤال رقم {question_id}"
        db.session.add(chat_session)
        db.session.commit()
        logging.info(f"Created new chat session with ID: {chat_session.id}")
    
    # Get chat messages with fresh data
    messages = ChatMessage.query.filter_by(chat_session_id=chat_session.id).order_by(ChatMessage.created_at.asc()).all()
    
    logging.info(f"Chat page loaded - Session: {chat_session.id}, Messages count: {len(messages)}")
    
    return render_template('chat.html', user=user, question=question, chat_session=chat_session, messages=messages)

@app.route('/send_message', methods=['POST'])
def send_message():
    """Send a chat message"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    chat_session_id = request.form.get('chat_session_id')
    message_content = request.form.get('message')
    
    logging.info(f"Chat message received - Session: {chat_session_id}, Message: {message_content}")
    
    if not all([chat_session_id, message_content]):
        flash('يرجى كتابة رسالة', 'error')
        return redirect(request.referrer or url_for('dashboard'))
    
    try:
        chat_session = ChatSession.query.get_or_404(chat_session_id)
        
        # Check if user owns this chat session
        if chat_session.user_id != user.id:
            flash('غير مصرح لك بالكتابة في هذه المحادثة', 'error')
            return redirect(url_for('dashboard'))
        
        # Save user message first
        user_message = ChatMessage()
        user_message.chat_session_id = chat_session.id
        user_message.question_id = chat_session.question_id
        user_message.message_type = 'user'
        user_message.content = message_content
        db.session.add(user_message)
        db.session.commit()  # Commit user message first
        
        logging.info(f"User message saved with ID: {user_message.id}")
        
        # Get conversation history (excluding current message since it's already saved)
        conversation_history = []
        previous_messages = ChatMessage.query.filter_by(chat_session_id=chat_session.id).order_by(ChatMessage.created_at.asc()).all()
        
        for msg in previous_messages:
            conversation_history.append({
                'type': msg.message_type,
                'content': msg.content
            })
        
        # Get subject from question if available
        question = Question.query.get(chat_session.question_id) if chat_session.question_id else None
        subject = question.subject if question else None
        
        # Get curriculum context
        curriculum_context = get_curriculum_context(user.academic_year, subject)
        
        logging.info(f"Getting AI response for chat - Subject: {subject}")
        
        # Get AI response
        ai_response = chat_with_ai(message_content, conversation_history, curriculum_context, user.academic_year, subject)
        
        if ai_response:
            # Save AI response
            ai_message = ChatMessage()
            ai_message.chat_session_id = chat_session.id
            ai_message.question_id = chat_session.question_id
            ai_message.message_type = 'ai'
            ai_message.content = ai_response
            db.session.add(ai_message)
            db.session.commit()
            
            logging.info(f"AI message saved with ID: {ai_message.id}")
        else:
            logging.error("AI response was empty")
            flash('حدث خطأ في الحصول على الرد من الذكاء الاصطناعي', 'error')
        
    except Exception as e:
        logging.error(f"Error in send_message: {e}")
        db.session.rollback()
        flash('حدث خطأ في إرسال الرسالة', 'error')
    
    return redirect(url_for('chat', question_id=chat_session.question_id))

@app.route('/upload_curriculum')
@app.route('/manage_curriculum')
def manage_curriculum():
    """Manage local curriculum files (Admin only)"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user or not user.is_admin:
        flash('هذه الصفحة مخصصة للمديرين فقط', 'error')
        return redirect(url_for('dashboard'))
    
    # Get list of curriculum files
    curriculum_dir = os.path.join('static', 'curriculum')
    curriculum_files = []
    
    if os.path.exists(curriculum_dir):
        for filename in os.listdir(curriculum_dir):
            if filename.endswith('.pdf') and not filename.startswith('.'):
                # Parse filename to get academic year and subject
                name_parts = filename.replace('.pdf', '').split('_')
                if len(name_parts) >= 2:
                    academic_year = name_parts[0] + '_' + name_parts[1]
                    subject = '_'.join(name_parts[2:]) if len(name_parts) > 2 else 'unknown'
                    
                    # Get display names
                    academic_years_dict = dict(get_academic_years())
                    subjects_dict = dict(get_subjects())
                    
                    curriculum_files.append({
                        'filename': filename,
                        'academic_year': academic_year,
                        'subject': subject,
                        'academic_year_display': academic_years_dict.get(academic_year, academic_year),
                        'subject_display': subjects_dict.get(subject, subject),
                        'file_size': os.path.getsize(os.path.join(curriculum_dir, filename))
                    })
    
    return render_template('manage_curriculum.html', 
                         curriculum_files=curriculum_files,
                         academic_years=get_academic_years(),
                         subjects=get_subjects())

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    """User profile page"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        # Handle profile update
        username = request.form.get('username')
        email = request.form.get('email')
        academic_year = request.form.get('academic_year')
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        
        # Validation
        if not all([username, email, academic_year]):
            flash('يرجى ملء جميع الحقول المطلوبة', 'error')
            return redirect(url_for('profile'))
        
        # Check if username is taken by another user
        existing_user = User.query.filter_by(username=username).first()
        if existing_user and existing_user.id != user.id:
            flash('اسم المستخدم موجود بالفعل', 'error')
            return redirect(url_for('profile'))
        
        # Check if email is taken by another user
        existing_email = User.query.filter_by(email=email).first()
        if existing_email and existing_email.id != user.id:
            flash('البريد الإلكتروني مستخدم بالفعل', 'error')
            return redirect(url_for('profile'))
        
        # Update user data
        user.username = username
        user.email = email
        user.academic_year = academic_year
        
        # Update password if provided
        if new_password:
            if not current_password:
                flash('يرجى إدخال كلمة المرور الحالية لتغيير كلمة المرور', 'error')
                return redirect(url_for('profile'))
            
            if not user.check_password(current_password):
                flash('كلمة المرور الحالية غير صحيحة', 'error')
                return redirect(url_for('profile'))
            
            user.set_password(new_password)
        
        try:
            db.session.commit()
            flash('تم تحديث الملف الشخصي بنجاح', 'success')
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error updating profile: {e}")
            flash('حدث خطأ أثناء تحديث الملف الشخصي', 'error')
        
        return redirect(url_for('profile'))
    
    # GET request - show profile page
    # Get user statistics
    total_questions = Question.query.filter_by(user_id=user.id).count()
    image_questions = Question.query.filter_by(user_id=user.id, question_type='image').count()
    text_questions = Question.query.filter_by(user_id=user.id, question_type='text').count()
    total_chats = ChatSession.query.filter_by(user_id=user.id).count()
    
    stats = {
        'total_questions': total_questions,
        'image_questions': image_questions,
        'text_questions': text_questions,
        'total_chats': total_chats
    }
    
    return render_template('profile.html', user=user, stats=stats, academic_years=get_academic_years())

# Admin Routes
@app.route('/admin')
def admin_dashboard():
    """Admin dashboard"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user or not user.is_admin:
        flash('هذه الصفحة مخصصة للمديرين فقط', 'error')
        return redirect(url_for('dashboard'))
    
    # Get statistics
    total_users = User.query.count()
    total_questions = Question.query.count()
    total_curriculum = Curriculum.query.count()
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    
    stats = {
        'total_users': total_users,
        'total_questions': total_questions,
        'total_curriculum': total_curriculum,
        'recent_users': recent_users
    }
    
    return render_template('admin/dashboard.html', user=user, stats=stats, get_academic_years=get_academic_years)

@app.route('/admin/users')
def admin_users():
    """Manage users"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user or not user.is_admin:
        flash('هذه الصفحة مخصصة للمديرين فقط', 'error')
        return redirect(url_for('dashboard'))
    
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', user=user, users=users, get_academic_years=get_academic_years)

@app.route('/admin/add_coins/<int:user_id>', methods=['POST'])
def admin_add_coins(user_id):
    """Add coins to a user"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    admin_user = User.query.get(session['user_id'])
    if not admin_user or not admin_user.is_admin:
        flash('هذه الصفحة مخصصة للمديرين فقط', 'error')
        return redirect(url_for('dashboard'))
    
    target_user = User.query.get_or_404(user_id)
    coins_to_add = request.form.get('coins', type=int)
    
    if coins_to_add and coins_to_add > 0:
        target_user.add_coins(coins_to_add)
        db.session.commit()
        flash(f'تم إضافة {coins_to_add} عملة للمستخدم {target_user.username}', 'success')
    else:
        flash('يرجى إدخال عدد صحيح من العملات', 'error')
    
    return redirect(url_for('admin_users'))

@app.route('/admin/setup')
def admin_setup():
    """Show admin setup page"""
    # Check if admin already exists
    admin_exists = User.query.filter_by(is_admin=True).first()
    
    if admin_exists:
        flash('يوجد مدير بالفعل في النظام', 'error')
        return redirect(url_for('login'))
    
    return render_template('create_admin.html')

@app.route('/admin/create_admin', methods=['POST'])
def create_admin_account():
    """Create admin account - only for initial setup"""
    # Check if admin already exists
    admin_exists = User.query.filter_by(is_admin=True).first()
    
    if admin_exists:
        flash('يوجد مدير بالفعل في النظام', 'error')
        return redirect(url_for('login'))
    
    # Create admin user
    admin_user = User()
    admin_user.username = 'admin'
    admin_user.email = 'admin@axera.com'
    admin_user.academic_year = 'grade_12'
    admin_user.coins = 1000
    admin_user.is_admin = True
    admin_user.set_password('admin123')
    
    db.session.add(admin_user)
    db.session.commit()
    
    flash('تم إنشاء حساب المدير بنجاح! اسم المستخدم: admin، كلمة المرور: admin123', 'success')
    return redirect(url_for('login'))

@app.route('/buy_coins')
def buy_coins():
    """Buy coins page"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        return redirect(url_for('login'))
    
    return render_template('buy_coins.html', user=user)

@app.route('/privacy_policy')
def privacy_policy():
    """Privacy policy page"""
    return render_template('privacy_policy.html')

@app.route('/terms_of_service')
def terms_of_service():
    """Terms of service page"""
    return render_template('terms_of_service.html')

@app.route('/refund_policy')
def refund_policy():
    """Refund policy page"""
    return render_template('refund_policy.html')

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500
