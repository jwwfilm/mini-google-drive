from app import db
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship dengan files
    files = db.relationship('UserFile', backref='owner', lazy=True)
    
    def set_password(self, password):
        """Hash password"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check password"""
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

class UserFile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer)
    content_type = db.Column(db.String(100))
    s3_key = db.Column(db.String(500))  # Path file di S3
    upload_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign key ke User
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Sharing functionality
    is_shared = db.Column(db.Boolean, default=False)
    share_token = db.Column(db.String(100), unique=True)
    
    def generate_share_token(self):
        """Generate unique share token"""
        self.share_token = str(uuid.uuid4())
    
    def __repr__(self):
        return f'<UserFile {self.original_filename}>'