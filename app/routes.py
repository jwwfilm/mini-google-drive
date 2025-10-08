from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app import db
from app.models import User, UserFile
from app.forms import LoginForm, RegisterForm, UploadForm
from flask import current_app, send_from_directory
from werkzeug.utils import secure_filename
import uuid
import os

# Create Blueprint
bp = Blueprint('main', __name__)

@bp.route('/')
@bp.route('/dashboard')
def dashboard():
    """Dashboard - show user files if logged in"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    # Get current user's files
    user = User.query.get(session['user_id'])
    files = UserFile.query.filter_by(user_id=session['user_id']).order_by(UserFile.upload_date.desc()).all()
    
    return render_template('index.html', user=user, files=files)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if 'user_id' in session:
        return redirect(url_for('main.dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        
        if user and user.check_password(form.password.data):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Login successful!', 'success')
            return redirect(url_for('main.dashboard'))
        else:
            flash('Invalid username or password!', 'error')
    
    return render_template('login.html', form=form)

@bp.route('/register', methods=['GET', 'POST'])
def register():
    """Register page"""
    if 'user_id' in session:
        return redirect(url_for('main.dashboard'))
    
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('main.login'))
    
    return render_template('register.html', form=form)

@bp.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.login'))

def allowed_file(filename):
    """Check if file extension is allowed"""
    ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'pdf', 'doc', 'docx', 'txt', 'zip'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@bp.route('/upload', methods=['GET', 'POST'])
def upload():
    """Upload file"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    form = UploadForm()
    if form.validate_on_submit():
        file = form.file.data
        
        if file and allowed_file(file.filename):
            # Generate unique filename
            original_filename = secure_filename(file.filename)
            file_ext = original_filename.rsplit('.', 1)[1].lower()
            unique_filename = f"{uuid.uuid4()}.{file_ext}"
            
            # Save file
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            
            # Save to database
            new_file = UserFile(
                filename=unique_filename,
                original_filename=original_filename,
                file_size=os.path.getsize(file_path),
                content_type=file.content_type,
                s3_key=unique_filename,
                user_id=session['user_id']

                )
            
            db.session.add(new_file)
            db.session.commit()
            
            flash('File uploaded successfully!', 'success')
            return redirect(url_for('main.dashboard'))
        else:
            flash('Invalid file type!', 'error')
    
    return render_template('upload.html', form=form)

@bp.route('/download/<int:file_id>')
def download(file_id):
    """Download file"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    file = UserFile.query.get_or_404(file_id)
    
    # Check if user owns the file
    if file.user_id != session['user_id']:
        flash('Unauthorized access!', 'error')
        return redirect(url_for('main.dashboard'))
    
    # Get absolute path
    upload_dir = os.path.join(os.getcwd(), 'app', 'static', 'uploads')
    file_path = os.path.join(upload_dir, file.filename)
    
    # Check if file exists
    if not os.path.exists(file_path):
        flash(f'File not found at: {file_path}', 'error')
        return redirect(url_for('main.dashboard'))
    
    return send_from_directory(
        upload_dir,
        file.filename,
        as_attachment=True,
        download_name=file.original_filename
    )

@bp.route('/delete/<int:file_id>')
def delete(file_id):
    """Delete file"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    file = UserFile.query.get_or_404(file_id)
    
    # Check if user owns the file
    if file.user_id != session['user_id']:
        flash('Unauthorized access!', 'error')
        return redirect(url_for('main.dashboard'))
    
    # Delete physical file
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], file.filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    
    # Delete from database
    db.session.delete(file)
    db.session.commit()
    
    flash('File deleted successfully!', 'success')
    return redirect(url_for('main.dashboard'))

@bp.route('/share/<int:file_id>')
def share(file_id):
    """Generate share link for file"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    file = UserFile.query.get_or_404(file_id)
    
    if file.user_id != session['user_id']:
        flash('Unauthorized access!', 'error')
        return redirect(url_for('main.dashboard'))
    
    if not file.share_token:
        file.generate_share_token()
        file.is_shared = True
        db.session.commit()
    
    share_url = url_for('main.shared_file', token=file.share_token, _external=True)
    flash(share_url, 'share')  # Special category untuk share link
    return redirect(url_for('main.dashboard'))

@bp.route('/shared/<token>')
def shared_file(token):
    """Preview shared file in page"""
    file = UserFile.query.filter_by(share_token=token, is_shared=True).first_or_404()
    return render_template('shared_view.html', file=file)

@bp.route('/shared/<token>/download')
def shared_download(token):
    """Download shared file"""
    file = UserFile.query.filter_by(share_token=token, is_shared=True).first_or_404()
    upload_dir = os.path.join(os.getcwd(), 'app', 'static', 'uploads')
    
    return send_from_directory(
        upload_dir,
        file.filename,
        as_attachment=True,
        download_name=file.original_filename
    )

@bp.route('/view/<int:file_id>')
def view(file_id):
    """View file in browser"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    file = UserFile.query.get_or_404(file_id)
    
    if file.user_id != session['user_id']:
        flash('Unauthorized access!', 'error')
        return redirect(url_for('main.dashboard'))
    
    return render_template('view.html', file=file)