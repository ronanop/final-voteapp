from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from blockchain import Blockchain
import json
import random
import string
import socket
import smtplib
import threading
import os

app = Flask(__name__)

# Production-ready configuration with environment variables
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production-please-set-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///voting_system.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Security settings for production
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# Default mail configuration (will be overridden by SMTP settings)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = None
app.config['MAIL_PASSWORD'] = None
app.config['MAIL_DEFAULT_SENDER'] = None
app.config['MAIL_TIMEOUT'] = 30  # 30 second timeout for reliability

db = SQLAlchemy(app)
mail = Mail(app)
blockchain = Blockchain(difficulty=2)

# In-memory OTP storage (in production, use Redis or database)
otp_store = {}

# Email Utility Functions
def get_smtp_settings():
    """Get active SMTP settings from database"""
    settings = SMTPSettings.query.filter_by(is_active=True).first()
    if settings:
        return {
            'MAIL_SERVER': settings.smtp_server,
            'MAIL_PORT': settings.smtp_port,
            'MAIL_USE_TLS': settings.use_tls,
            'MAIL_USE_SSL': settings.use_ssl,
            'MAIL_USERNAME': settings.smtp_username,
            'MAIL_PASSWORD': settings.smtp_password,
            'MAIL_DEFAULT_SENDER': (settings.sender_email, settings.sender_name)
        }
    return None

def update_mail_config():
    """Update Flask-Mail configuration from database settings"""
    settings = get_smtp_settings()
    if settings:
        # Set all mail configuration
        app.config['MAIL_SERVER'] = settings['MAIL_SERVER']
        app.config['MAIL_PORT'] = settings['MAIL_PORT']
        app.config['MAIL_USERNAME'] = settings['MAIL_USERNAME']
        app.config['MAIL_PASSWORD'] = settings['MAIL_PASSWORD']
        app.config['MAIL_DEFAULT_SENDER'] = settings['MAIL_DEFAULT_SENDER']
        app.config['MAIL_TIMEOUT'] = 30  # Increased timeout for reliability
        
        # Configure TLS/SSL properly - ensure they don't conflict
        import ssl
        
        if settings['MAIL_USE_SSL']:
            # SSL mode (port 465)
            app.config['MAIL_USE_SSL'] = True
            app.config['MAIL_USE_TLS'] = False
            # Create permissive SSL context for better compatibility
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            app.config['MAIL_SSL_CONTEXT'] = ssl_context
        else:
            # TLS mode (port 587) - recommended for Gmail
            app.config['MAIL_USE_TLS'] = True
            app.config['MAIL_USE_SSL'] = False
            # Create TLS context with relaxed verification for compatibility
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            app.config['MAIL_SSL_CONTEXT'] = ssl_context
        
        # Reinitialize Mail instance - Flask-Mail handles SSL/TLS properly
        global mail
        mail = Mail()
        mail.init_app(app)
        
        print(f"[INFO] Mail config: {settings['MAIL_SERVER']}:{settings['MAIL_PORT']}, TLS={app.config['MAIL_USE_TLS']}, SSL={app.config['MAIL_USE_SSL']}")
    else:
        print("[WARNING] No SMTP settings found in database")

def generate_otp(length=6):
    """Generate a random OTP code"""
    return ''.join(random.choices(string.digits, k=length))

def test_basic_connectivity(host, port, timeout=5):
    """Test basic TCP connectivity to SMTP server"""
    try:
        print(f"[DEBUG] Testing basic TCP connection to {host}:{port}...")
        test_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        test_socket.settimeout(timeout)
        result = test_socket.connect_ex((host, port))
        test_socket.close()
        
        if result == 0:
            print(f"[DEBUG] TCP connection successful to {host}:{port}")
            return True, None
        else:
            return False, f"Cannot reach {host}:{port}. Firewall or network issue? Error code: {result}"
    except socket.gaierror as e:
        return False, f"DNS resolution failed for {host}. Check server address."
    except socket.timeout:
        return False, f"Connection timeout to {host}:{port}. Check firewall/antivirus settings."
    except Exception as e:
        return False, f"Connection test failed: {str(e)}"

def test_smtp_connection(settings):
    """Test SMTP connection before sending email"""
    try:
        server_host = settings['MAIL_SERVER']
        server_port = settings['MAIL_PORT']
        
        print(f"[DEBUG] Testing SMTP connection to {server_host}:{server_port}")
        
        # First, test basic connectivity
        basic_ok, basic_error = test_basic_connectivity(server_host, server_port, timeout=10)
        if not basic_ok:
            return False, basic_error
        
        # Now test SMTP connection with longer timeout
        socket.setdefaulttimeout(20)  # Increased timeout for slower connections
        
        print(f"[DEBUG] Establishing SMTP connection...")
        if settings['MAIL_USE_SSL']:
            server = smtplib.SMTP_SSL(server_host, server_port, timeout=20)
        else:
            server = smtplib.SMTP(server_host, server_port, timeout=20)
            if settings['MAIL_USE_TLS']:
                print(f"[DEBUG] Starting TLS...")
                server.starttls()
        
        print(f"[DEBUG] Testing authentication...")
        # Test login
        server.login(settings['MAIL_USERNAME'], settings['MAIL_PASSWORD'])
        server.quit()
        print(f"[DEBUG] SMTP connection test successful")
        return True, None
    except smtplib.SMTPAuthenticationError as e:
        error_msg = str(e)
        print(f"[ERROR] SMTP Authentication failed: {error_msg}")
        return False, "SMTP authentication failed. Check your username and password. For Gmail, use an App Password (not regular password)."
    except socket.timeout:
        print(f"[ERROR] SMTP connection timeout")
        troubleshooting = (
            "Connection timeout. Possible causes:\n"
            "1. Firewall or antivirus blocking SMTP (ports 587/465)\n"
            "2. Incorrect SMTP server or port\n"
            "3. Network connectivity issues\n"
            "4. Try using port 465 with SSL instead of 587 with TLS\n"
            "For Gmail: smtp.gmail.com, Port 465 (SSL) or 587 (TLS)"
        )
        return False, troubleshooting
    except smtplib.SMTPServerDisconnected as e:
        error_msg = str(e)
        print(f"[ERROR] SMTP server disconnected: {error_msg}")
        return False, f"SMTP server disconnected. Check if port {server_port} is correct. For SSL use 465, for TLS use 587."
    except Exception as e:
        error_msg = str(e)
        error_type = type(e).__name__
        print(f"[ERROR] SMTP connection test failed: {error_msg} (Type: {error_type})")
        return False, f"Failed to connect to SMTP server: {error_msg}"

def send_email_direct_smtp(settings, recipient_email, subject, html_body):
    """Send email directly using smtplib (fast and reliable)"""
    try:
        server_host = settings['MAIL_SERVER']
        server_port = settings['MAIL_PORT']
        
        # SSL connections need longer timeout for handshake
        if settings['MAIL_USE_SSL']:
            socket.setdefaulttimeout(20)  # Longer timeout for SSL handshake
            connection_timeout = 20
        else:
            socket.setdefaulttimeout(10)  # Standard timeout for TLS
            connection_timeout = 10
        
        # Get sender info
        sender_info = settings['MAIL_DEFAULT_SENDER']
        if isinstance(sender_info, tuple):
            sender_email = sender_info[0]
            sender_name = sender_info[1] if len(sender_info) > 1 else "Blockchain Voting System"
        else:
            sender_email = sender_info
            sender_name = "Blockchain Voting System"
        
        # Create message
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = f"{sender_name} <{sender_email}>"
        msg['To'] = recipient_email
        
        # Add HTML body
        html_part = MIMEText(html_body, 'html')
        msg.attach(html_part)
        
        # Connect and send with proper SSL/TLS handling
        try:
            if settings['MAIL_USE_SSL']:
                # SSL mode - port usually 465
                print(f"[DEBUG] Connecting via SSL to {server_host}:{server_port}...")
                server = smtplib.SMTP_SSL(server_host, server_port, timeout=connection_timeout)
            else:
                # TLS mode - port usually 587
                print(f"[DEBUG] Connecting to {server_host}:{server_port}...")
                server = smtplib.SMTP(server_host, server_port, timeout=connection_timeout)
                if settings['MAIL_USE_TLS']:
                    print(f"[DEBUG] Starting TLS...")
                    server.starttls()
            
            print(f"[DEBUG] Authenticating...")
            server.login(settings['MAIL_USERNAME'], settings['MAIL_PASSWORD'])
            print(f"[DEBUG] Sending message...")
            server.send_message(msg)
            server.quit()
            print(f"[SUCCESS] Email sent successfully to {recipient_email}")
            return True, "Email sent successfully"
            
        except (socket.timeout, OSError) as timeout_error:
            error_msg = str(timeout_error)
            # Check if it's an SSL handshake timeout
            if "handshake" in error_msg.lower() or "ssl" in error_msg.lower():
                suggestion = (
                    "SSL handshake timeout. Try:\n"
                    "1. Use port 587 with TLS instead of 465 with SSL\n"
                    "2. Check firewall/antivirus settings\n"
                    "3. Verify SMTP server and port are correct\n"
                    "For Gmail: Use port 587 with TLS (not SSL)"
                )
                return False, f"SSL connection failed: {error_msg}\n\n{suggestion}"
            else:
                return False, f"Connection timeout: {error_msg}. Check network and firewall settings."
        
    except Exception as e:
        error_msg = str(e)
        print(f"[ERROR] Direct SMTP send failed: {error_msg}")
        error_type = type(e).__name__
        
        # Provide helpful suggestions based on error type
        if "handshake" in error_msg.lower() or "ssl" in error_msg.lower():
            return False, (
                f"SSL/TLS handshake failed: {error_msg}\n\n"
                "Solution: Try switching to TLS (port 587) instead of SSL (port 465).\n"
                "In admin settings, uncheck 'Use SSL' and check 'Use TLS'."
            )
        elif "timeout" in error_msg.lower():
            return False, f"Connection timeout: {error_msg}. The server may be slow or blocked by firewall."
        else:
            return False, f"Failed to send email: {error_msg}"

def _send_email_sync(settings, email, subject, body):
    """Simple and reliable email sending using smtplib with proper SSL handling"""
    try:
        server_host = settings['MAIL_SERVER']
        server_port = settings['MAIL_PORT']
        username = settings['MAIL_USERNAME']
        password = settings['MAIL_PASSWORD']
        
        print(f"[DEBUG] Sending email to {email}")
        print(f"[DEBUG] Server: {server_host}:{server_port}, TLS: {settings['MAIL_USE_TLS']}, SSL: {settings['MAIL_USE_SSL']}")
        
        # Get sender info
        sender_info = settings['MAIL_DEFAULT_SENDER']
        if isinstance(sender_info, tuple):
            sender_email = sender_info[0]
        else:
            sender_email = sender_info
        
        # Create email message
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        import ssl
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = sender_email
        msg['To'] = email
        
        html_part = MIMEText(body, 'html')
        msg.attach(html_part)
        
        # Connect with proper SSL/TLS handling
        socket.setdefaulttimeout(30)
        
        if settings['MAIL_USE_SSL']:
            # SSL mode - create SSL context with relaxed settings
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            server = smtplib.SMTP_SSL(server_host, server_port, timeout=30, context=context)
        else:
            # TLS mode - start with plain connection, then upgrade
            server = smtplib.SMTP(server_host, server_port, timeout=30)
            if settings['MAIL_USE_TLS']:
                # Create TLS context with relaxed settings
                context = ssl.create_default_context()
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE
                server.starttls(context=context)
        
        # Authenticate and send
        server.login(username, password)
        server.send_message(msg)
        server.quit()
        
        print(f"[SUCCESS] Email sent successfully to {email}")
        return True, "OTP sent successfully"
        
    except smtplib.SMTPAuthenticationError as e:
        error_msg = str(e)
        print(f"[ERROR] SMTP Authentication failed: {error_msg}")
        return False, f"Authentication failed. Check username/password. For Gmail, use App Password (not regular password)."
    except smtplib.SMTPServerDisconnected as e:
        error_msg = str(e)
        print(f"[ERROR] SMTP Server disconnected: {error_msg}")
        return False, f"Server disconnected. Check port - use 587 for TLS or 465 for SSL."
    except (socket.timeout, OSError, ConnectionError, ssl.SSLError) as e:
        error_msg = str(e)
        print(f"[ERROR] Connection error: {error_msg}")
        error_type = type(e).__name__
        print(f"[ERROR] Error type: {error_type}")
        
        if "handshake" in error_msg.lower() or "ssl" in error_msg.lower() or "_ssl" in error_msg.lower() or isinstance(e, ssl.SSLError):
            return False, (
                f"SSL/TLS handshake failed: {error_msg}\n\n"
                "This is often caused by:\n"
                "1. Firewall or antivirus blocking SSL/TLS connections\n"
                "2. Network restrictions\n"
                "3. Antivirus intercepting secure connections\n\n"
                "Try:\n"
                "- Temporarily disable antivirus/firewall\n"
                "- Check if corporate network is blocking SMTP\n"
                "- Verify port 587 (TLS) is not blocked"
            )
        return False, f"Connection failed ({error_type}): {error_msg}. Check server address, port, and firewall settings."
    except Exception as e:
        error_msg = str(e)
        error_type = type(e).__name__
        print(f"[ERROR] Email send failed ({error_type}): {error_msg}")
        import traceback
        print(f"[ERROR] Full traceback:\n{traceback.format_exc()}")
        return False, f"Failed to send email: {error_msg}"

def send_otp_email(email, otp_code, purpose='verification', async_mode=False):
    """Send OTP email - simple and reliable approach using Flask-Mail"""
    try:
        settings = get_smtp_settings()
        if not settings:
            return False, "SMTP settings not configured. Please configure SMTP in admin settings."
        
        # Verify settings are complete
        if not settings.get('MAIL_USERNAME') or not settings.get('MAIL_PASSWORD'):
            return False, "SMTP username and password are required."
        if not settings.get('MAIL_SERVER') or not settings.get('MAIL_PORT'):
            return False, "SMTP server address and port are required."
        
        print(f"[INFO] Sending OTP email to {email}")
        
        # Prepare email content
        if purpose == 'verification':
            subject = 'Email Verification OTP - Blockchain Voting System'
            body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px; background: #f4f4f4; border-radius: 10px;">
                    <h2 style="color: #6366f1;">Email Verification</h2>
                    <p>Thank you for registering with Blockchain Voting System!</p>
                    <p>Your OTP code for email verification is:</p>
                    <div style="background: white; padding: 20px; border-radius: 8px; text-align: center; margin: 20px 0;">
                        <h1 style="color: #6366f1; font-size: 32px; letter-spacing: 5px; margin: 0;">{otp_code}</h1>
                    </div>
                    <p>This code will expire in 10 minutes.</p>
                    <p style="color: #666; font-size: 12px; margin-top: 30px;">
                        If you didn't request this code, please ignore this email.
                    </p>
                </div>
            </body>
            </html>
            """
        else:
            subject = 'OTP Code - Blockchain Voting System'
            body = f"Your OTP code is: {otp_code}. It expires in 10 minutes."
        
        # Simple synchronous sending - most reliable
        return _send_email_sync(settings, email, subject, body)
                
    except Exception as e:
        error_msg = str(e)
        print(f"[ERROR] Error in send_otp_email: {error_msg}")
        return False, f"Error sending email: {error_msg}"

def save_otp(email, otp_code, purpose='verification', expiry_minutes=10):
    """Save OTP to database"""
    # Delete old OTPs for this email and purpose
    OTP.query.filter_by(email=email, purpose=purpose, is_verified=False).delete()
    
    expires_at = datetime.utcnow() + timedelta(minutes=expiry_minutes)
    otp = OTP(
        email=email,
        otp_code=otp_code,
        purpose=purpose,
        expires_at=expires_at
    )
    db.session.add(otp)
    db.session.commit()
    return otp

def verify_otp(email, otp_code, purpose='verification'):
    """Verify OTP code"""
    otp = OTP.query.filter_by(
        email=email,
        otp_code=otp_code,
        purpose=purpose,
        is_verified=False
    ).first()
    
    if not otp:
        return False, "Invalid OTP code"
    
    if datetime.utcnow() > otp.expires_at:
        db.session.delete(otp)
        db.session.commit()
        return False, "OTP has expired"
    
    # Mark as verified
    otp.is_verified = True
    db.session.commit()
    return True, "OTP verified successfully"

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Election(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    candidates = db.relationship('Candidate', backref='election', lazy=True, cascade='all, delete-orphan')


class Candidate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    election_id = db.Column(db.Integer, db.ForeignKey('election.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SMTPSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    smtp_server = db.Column(db.String(200), nullable=False)
    smtp_port = db.Column(db.Integer, nullable=False)
    use_tls = db.Column(db.Boolean, default=True)
    use_ssl = db.Column(db.Boolean, default=False)
    smtp_username = db.Column(db.String(200), nullable=False)
    smtp_password = db.Column(db.String(500), nullable=False)  # Encrypted in production
    sender_email = db.Column(db.String(200), nullable=False)
    sender_name = db.Column(db.String(200), default='Blockchain Voting System')
    is_active = db.Column(db.Boolean, default=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class OTP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(200), nullable=False, index=True)
    otp_code = db.Column(db.String(10), nullable=False)
    purpose = db.Column(db.String(50), default='verification')  # 'verification', 'password_reset', etc.
    is_verified = db.Column(db.Boolean, default=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# Routes
@app.route('/')
def index():
    """Home page showing active elections"""
    elections = Election.query.filter_by(is_active=True).all()
    return render_template('index.html', elections=elections)


@app.route('/send_otp', methods=['POST'])
def send_otp_endpoint():
    """API endpoint to send OTP (separate from registration)"""
    data = request.json
    email = data.get('email')
    username = data.get('username')
    
    if not email:
        return jsonify({'success': False, 'message': 'Email is required'}), 400
    
    # Validate email format
    if '@' not in email or '.' not in email.split('@')[1]:
        return jsonify({'success': False, 'message': 'Invalid email format'}), 400
    
    # Check if email already exists
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': 'Email already registered'}), 400
    
    # Check if username already exists (if provided)
    if username and User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': 'Username already exists'}), 400
    
    # Check if SMTP is configured
    smtp_settings = get_smtp_settings()
    if not smtp_settings:
        return jsonify({
            'success': False, 
            'message': 'SMTP not configured. Please contact administrator or register without email verification.'
        }), 400
    
    # Generate and save OTP
    otp = generate_otp()
    save_otp(email, otp, 'verification')
    
    # Send OTP email - use synchronous mode for registration to ensure reliability
    print(f"[DEBUG] Registration: Sending OTP to {email} synchronously...")
    success, message = send_otp_email(email, otp, 'verification', async_mode=False)
    
    if success:
        print(f"[SUCCESS] Registration: OTP sent successfully to {email}")
        return jsonify({
            'success': True, 
            'message': 'OTP sent successfully! Please check your email inbox (and spam folder).'
        })
    else:
        print(f"[ERROR] Registration: Failed to send OTP to {email}: {message}")
        return jsonify({
            'success': False, 
            'message': message
        }), 400


@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        otp_code = request.form.get('otp_code')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'error')
            return render_template('register.html', email=email)
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists', 'error')
            return render_template('register.html', email=email)
        
        # Check if SMTP is configured
        smtp_settings = get_smtp_settings()
        
        # If OTP is provided, verify it
        if otp_code:
            is_valid, message = verify_otp(email, otp_code, 'verification')
            if not is_valid:
                flash(message, 'error')
                return render_template('register.html', email=email, username=username, otp_sent=True)
        
        # If OTP is required but not provided, redirect back
        if smtp_settings and not otp_code:
            flash('Please verify your email with the OTP code', 'warning')
            return render_template('register.html', email=email, username=username, otp_sent=True)
        
        # Create user
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/resend_otp', methods=['POST'])
def resend_otp():
    """Resend OTP code"""
    email = request.json.get('email')
    if not email:
        return jsonify({'success': False, 'message': 'Email required'}), 400
    
    otp = generate_otp()
    save_otp(email, otp, 'verification')
    # Use synchronous mode for resend to ensure reliability
    print(f"[DEBUG] Resend OTP: Sending OTP to {email} synchronously...")
    success, message = send_otp_email(email, otp, 'verification', async_mode=False)
    
    if success:
        return jsonify({'success': True, 'message': 'OTP resent successfully! Please check your email.'})
    else:
        return jsonify({'success': False, 'message': message}), 400


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')


@app.route('/change_password', methods=['GET', 'POST'])
def change_password():
    """Change user password"""
    if 'user_id' not in session:
        flash('Please login to change your password', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Get current user
        user = User.query.get(session['user_id'])
        if not user:
            flash('User not found', 'error')
            return redirect(url_for('login'))
        
        # Verify current password
        if not user.check_password(current_password):
            flash('Current password is incorrect', 'error')
            return render_template('change_password.html')
        
        # Validate new password
        if not new_password or len(new_password) < 6:
            flash('New password must be at least 6 characters long', 'error')
            return render_template('change_password.html')
        
        # Check if new password matches confirmation
        if new_password != confirm_password:
            flash('New password and confirmation do not match', 'error')
            return render_template('change_password.html')
        
        # Check if new password is same as current
        if user.check_password(new_password):
            flash('New password must be different from current password', 'error')
            return render_template('change_password.html')
        
        # Update password
        user.set_password(new_password)
        db.session.commit()
        
        flash('Password changed successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('change_password.html')


@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))


@app.route('/election/<int:election_id>')
def election_detail(election_id):
    """Election detail page"""
    election = Election.query.get_or_404(election_id)
    candidates = Candidate.query.filter_by(election_id=election_id).all()
    
    has_voted = False
    if 'user_id' in session:
        has_voted = blockchain.get_balance(str(session['user_id']), election_id)
    
    return render_template('election_detail.html', 
                         election=election, 
                         candidates=candidates,
                         has_voted=has_voted)


@app.route('/vote', methods=['POST'])
def vote():
    """Submit a vote"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Please login to vote'}), 401
    
    election_id = request.json.get('election_id')
    candidate_id = request.json.get('candidate_id')
    voter_id = str(session['user_id'])
    
    # Validate election exists and is active
    election = Election.query.get(election_id)
    if not election:
        return jsonify({'success': False, 'message': 'Election not found'}), 404
    
    if not election.is_active:
        return jsonify({'success': False, 'message': 'Election is not active'}), 400
    
    # Check if user has already voted
    if blockchain.get_balance(voter_id, election_id):
        return jsonify({'success': False, 'message': 'You have already voted in this election'}), 400
    
    # Validate candidate exists
    candidate = Candidate.query.get(candidate_id)
    if not candidate or candidate.election_id != election_id:
        return jsonify({'success': False, 'message': 'Invalid candidate'}), 400
    
    # Create vote transaction
    vote_transaction = {
        'voter_id': voter_id,
        'election_id': election_id,
        'candidate_id': candidate_id,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    # Add vote to blockchain
    blockchain.add_vote(vote_transaction)
    blockchain.mine_pending_votes()
    
    return jsonify({
        'success': True,
        'message': 'Vote recorded successfully!',
        'block_index': len(blockchain.chain) - 1
    })


@app.route('/results/<int:election_id>')
def results(election_id):
    """View election results"""
    election = Election.query.get_or_404(election_id)
    candidates = Candidate.query.filter_by(election_id=election_id).all()
    
    # Get results from blockchain
    vote_counts = blockchain.get_election_results(election_id)
    
    # Prepare results with candidate names
    results_data = []
    for candidate in candidates:
        results_data.append({
            'candidate_id': candidate.id,
            'name': candidate.name,
            'votes': vote_counts.get(candidate.id, 0)
        })
    
    # Sort by votes (descending)
    results_data.sort(key=lambda x: x['votes'], reverse=True)
    
    total_votes = sum(result['votes'] for result in results_data)
    
    return render_template('results.html',
                         election=election,
                         results=results_data,
                         total_votes=total_votes)


@app.route('/admin')
def admin():
    """Admin dashboard"""
    if 'user_id' not in session or not session.get('is_admin'):
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('index'))
    
    elections = Election.query.all()
    return render_template('admin.html', elections=elections)


@app.route('/admin/settings', methods=['GET', 'POST'])
def admin_settings():
    """Admin settings for SMTP configuration"""
    if 'user_id' not in session or not session.get('is_admin'):
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        smtp_server = request.form.get('smtp_server')
        smtp_port = int(request.form.get('smtp_port'))
        use_tls = request.form.get('use_tls') == 'on'
        use_ssl = request.form.get('use_ssl') == 'on'
        smtp_username = request.form.get('smtp_username')
        smtp_password = request.form.get('smtp_password')
        sender_email = request.form.get('sender_email')
        sender_name = request.form.get('sender_name', 'Blockchain Voting System')
        
        # Deactivate all existing settings
        SMTPSettings.query.update({'is_active': False})
        
        # Create new settings
        smtp_settings = SMTPSettings(
            smtp_server=smtp_server,
            smtp_port=smtp_port,
            use_tls=use_tls,
            use_ssl=use_ssl,
            smtp_username=smtp_username,
            smtp_password=smtp_password,
            sender_email=sender_email,
            sender_name=sender_name,
            is_active=True
        )
        
        db.session.add(smtp_settings)
        db.session.commit()
        
        # Update mail config
        update_mail_config()
        
        flash('SMTP settings saved successfully!', 'success')
        return redirect(url_for('admin_settings'))
    
    # Get current settings
    current_settings = SMTPSettings.query.filter_by(is_active=True).first()
    
    return render_template('admin_settings.html', settings=current_settings)


@app.route('/admin/test_connection', methods=['POST'])
def test_connection():
    """Test SMTP connection without sending email"""
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Admin privileges required'}), 403
    
    try:
        settings = get_smtp_settings()
        if not settings:
            return jsonify({
                'success': False,
                'message': 'SMTP settings not configured. Please configure SMTP settings first.'
            }), 400
        
        # Test connection
        connection_ok, connection_error = test_smtp_connection(settings)
        
        if connection_ok:
            return jsonify({
                'success': True,
                'message': f'SMTP connection successful! Server: {settings["MAIL_SERVER"]}:{settings["MAIL_PORT"]}'
            })
        else:
            return jsonify({
                'success': False,
                'message': connection_error
            }), 400
    except Exception as e:
        try:
            error_msg = str(e)
        except (UnicodeEncodeError, UnicodeDecodeError):
            error_msg = "An encoding error occurred."
        return jsonify({
            'success': False,
            'message': f'Connection test error: {error_msg}'
        }), 500

@app.route('/admin/test_email', methods=['POST'])
def test_email():
    """Test email configuration"""
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Admin privileges required'}), 403
    
    test_email_address = request.json.get('test_email')
    if not test_email_address:
        return jsonify({'success': False, 'message': 'Email address required'}), 400
    
    try:
        # First test connection
        settings = get_smtp_settings()
        if not settings:
            return jsonify({
                'success': False,
                'message': 'SMTP settings not configured. Please configure SMTP settings first.'
            }), 400
        
        # For test email, use async_mode=False to get immediate feedback
        # Generate test OTP
        test_otp = generate_otp()
        success, message = send_otp_email(test_email_address, test_otp, 'verification', async_mode=False)
        
        if success:
            return jsonify({
                'success': True,
                'message': f'Test email sent successfully to {test_email_address}! Check your inbox (and spam folder).'
            })
        else:
            return jsonify({
                'success': False,
                'message': message
            }), 400
    except Exception as e:
        # Safely get error message without encoding issues
        try:
            error_msg = str(e)
        except (UnicodeEncodeError, UnicodeDecodeError):
            error_msg = "An encoding error occurred. Please check your SMTP configuration."
        return jsonify({
            'success': False,
            'message': f'Error sending test email: {error_msg}'
        }), 500


@app.route('/admin/create_election', methods=['GET', 'POST'])
def create_election():
    """Create a new election (Admin only)"""
    if 'user_id' not in session or not session.get('is_admin'):
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        start_date = datetime.fromisoformat(request.form.get('start_date'))
        end_date = datetime.fromisoformat(request.form.get('end_date'))
        
        election = Election(
            title=title,
            description=description,
            start_date=start_date,
            end_date=end_date,
            is_active=True
        )
        db.session.add(election)
        db.session.flush()  # Get the election ID
        
        # Add candidates
        candidate_names = request.form.getlist('candidate_name')
        candidate_descriptions = request.form.getlist('candidate_description')
        
        for name, desc in zip(candidate_names, candidate_descriptions):
            if name.strip():
                candidate = Candidate(
                    name=name.strip(),
                    description=desc.strip() if desc else '',
                    election_id=election.id
                )
                db.session.add(candidate)
        
        db.session.commit()
        flash('Election created successfully!', 'success')
        return redirect(url_for('admin'))
    
    return render_template('create_election.html')


@app.route('/admin/delete_election/<int:election_id>', methods=['POST'])
def delete_election(election_id):
    """Delete an election (Admin only)"""
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Admin privileges required'}), 403
    
    election = Election.query.get_or_404(election_id)
    
    try:
        # Delete the election (candidates will be deleted automatically due to cascade)
        db.session.delete(election)
        db.session.commit()
        flash('Election deleted successfully!', 'success')
        return jsonify({
            'success': True,
            'message': 'Election deleted successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error deleting election: {str(e)}'
        }), 500


@app.route('/blockchain')
def blockchain_explorer():
    """Blockchain explorer GUI"""
    chain_data = blockchain.get_chain()
    total_votes = sum(len(block['votes']) for block in chain_data)
    
    # Get election and candidate names for votes
    for block in chain_data:
        for vote in block['votes']:
            try:
                election_id = int(vote.get('election_id')) if vote.get('election_id') else None
                candidate_id = int(vote.get('candidate_id')) if vote.get('candidate_id') else None
                
                if election_id:
                    election = Election.query.get(election_id)
                    if election:
                        vote['election_name'] = election.title
                
                if candidate_id:
                    candidate = Candidate.query.get(candidate_id)
                    if candidate:
                        vote['candidate_name'] = candidate.name
            except (ValueError, TypeError):
                pass  # Skip if conversion fails
    
    return render_template('blockchain_explorer.html',
                         chain=chain_data,
                         pending_votes=blockchain.pending_votes,
                         is_valid=blockchain.is_chain_valid(),
                         total_blocks=len(blockchain.chain),
                         total_votes=total_votes,
                         pending_count=len(blockchain.pending_votes),
                         difficulty=blockchain.difficulty)


@app.route('/api/blockchain')
def api_blockchain():
    """API endpoint to view blockchain"""
    return jsonify({
        'chain': blockchain.get_chain(),
        'pending_votes': blockchain.pending_votes,
        'is_valid': blockchain.is_chain_valid(),
        'length': len(blockchain.chain)
    })


@app.route('/api/stats')
def api_stats():
    """API endpoint for blockchain statistics"""
    total_votes = sum(len(block.votes) for block in blockchain.chain)
    is_valid = blockchain.is_chain_valid()
    validation_error = None if is_valid else blockchain.get_validation_error()
    return jsonify({
        'total_blocks': len(blockchain.chain),
        'total_votes': total_votes,
        'pending_votes': len(blockchain.pending_votes),
        'is_valid': is_valid,
        'validation_error': validation_error,
        'difficulty': blockchain.difficulty
    })


@app.route('/api/repair-chain', methods=['POST'])
def repair_chain():
    """API endpoint to repair the blockchain"""
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Admin privileges required'}), 403
    
    try:
        blockchain.repair_chain()
        is_valid = blockchain.is_chain_valid()
        return jsonify({
            'success': True,
            'message': 'Blockchain repaired successfully',
            'is_valid': is_valid
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error repairing chain: {str(e)}'
        }), 500




# Initialize database and create admin user
def init_db():
    """Initialize database and create default admin user"""
    with app.app_context():
        db.create_all()
        
        # Create admin user if it doesn't exist (only in development)
        if os.environ.get('FLASK_ENV') != 'production':
            if not User.query.filter_by(username='admin').first():
                admin = User(username='admin', email='admin@example.com', is_admin=True)
                admin.set_password('admin123')
                db.session.add(admin)
                db.session.commit()
                print("Admin user created: username='admin', password='admin123'")
        
        # Update mail config if SMTP settings exist
        update_mail_config()

# Initialize on startup
init_db()

if __name__ == '__main__':
    # Production settings
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', 5000))
    
    app.run(debug=debug_mode, host=host, port=port)

