import os
from datetime import datetime, timezone
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_from_directory
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_socketio import SocketIO, emit, join_room, leave_room
from models import db, User, Appointment, MedicalRecord, Medication, Message, Prescription, EmergencyCard

app = Flask(__name__)
app.config['SECRET_KEY'] = 'meditrack_secret_key_2026'
basedir = os.path.abspath(os.path.dirname(__file__))

# Database Configuration (MySQL)
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:123456@localhost/meditrack'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB limit

# File Upload Configuration
UPLOAD_FOLDER = os.path.join(basedir, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx'}

db.init_app(app)
bcrypt = Bcrypt(app)
socketio = SocketIO(app, cors_allowed_origins="*")

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = ''

@app.context_processor
def inject_now():
    now = datetime.now(timezone.utc)
    return {'now': now, 'today': now.strftime('%Y-%m-%d')}

def safe_commit():
    try:
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Database error: {e}")
        return False

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def format_filesize(size_bytes):
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes // 1024} KB"
    return f"{size_bytes / (1024*1024):.1f} MB"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def seed_demo_data():
    """Initializes the database with sample data for testing."""
    if User.query.filter_by(email='demo@meditrack.com').first():
        return

    try:
        pw_hash = bcrypt.generate_password_hash('password').decode('utf-8')
        
        # Patients
        patient = User(first_name='John', last_name='Doe', email='demo@meditrack.com', password_hash=pw_hash, role='patient')
        db.session.add(patient)
        
        # Doctors
        doctors = [
            User(first_name='Sarah', last_name='Smith', email='smith@meditrack.com', password_hash=pw_hash, role='doctor', speciality='cardiology', experience='16 years'),
            User(first_name='James', last_name='Wilson', email='wilson@meditrack.com', password_hash=pw_hash, role='doctor', speciality='cardiology', experience='12 years'),
            User(first_name='Mark', last_name='Patel', email='patel@meditrack.com', password_hash=pw_hash, role='doctor', speciality='general', experience='10 years'),
            User(first_name='Rachel', last_name='Kim', email='kim@meditrack.com', password_hash=pw_hash, role='doctor', speciality='general', experience='8 years'),
        ]
        db.session.add_all(doctors)
        db.session.flush()

        # Related Data
        db.session.add_all([
            Appointment(patient_id=patient.id, doctor_name='Dr. Sarah Smith', speciality='Cardiology', date='2026-03-19', time='10:00 AM'),
            EmergencyCard(patient_id=patient.id, blood_type='O+', allergies='Penicillin', emergency_contact_name='Jane Doe', emergency_contact_phone='+92-300-1234567'),
            Medication(patient_id=patient.id, name='Aspirin', dosage='100mg', instruction='With breakfast', schedule_time='8:00 AM', taken_today=True),
        ])

        if safe_commit():
            print("✅ Database successfully seeded.")
    except Exception as e:
        db.session.rollback()
        print(f"❌ Seeding error: {e}")

# --- Authentication Routes ---

@app.route('/')
def landing():
    return render_template('screen1_landing.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        
        if user:
            if user.is_locked:
                flash('Account locked due to multiple failed login attempts.', 'error')
                return render_template('screen3_login.html')
                
            if bcrypt.check_password_hash(user.password_hash, password):
                user.failed_login_attempts = 0
                safe_commit()
                login_user(user)
                return redirect(url_for('dashboard'))
            else:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= 5:
                    user.is_locked = True
                safe_commit()
                
        flash('Invalid email or password.', 'error')
    return render_template('screen3_login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        if User.query.filter_by(email=email).first():
            flash('An account with that email already exists.', 'error')
            return redirect(url_for('signup'))

        user = User(
            first_name=request.form.get('first_name', '').strip(),
            last_name=request.form.get('last_name', '').strip(),
            email=email,
            password_hash=bcrypt.generate_password_hash(request.form.get('password', '')).decode('utf-8'),
            role=request.form.get('role', 'patient')
        )
        db.session.add(user)
        if safe_commit():
            login_user(user)
            return redirect(url_for('dashboard'))
    return render_template('signup.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('landing'))

# --- Dashboard & Core Features ---

@app.route('/dashboard')
@login_required
def dashboard():
    upcoming = Appointment.query.filter_by(patient_id=current_user.id, status='confirmed').order_by(Appointment.date).all()
    medications = Medication.query.filter_by(patient_id=current_user.id).all()
    unread_msgs = Message.query.filter_by(receiver_id=current_user.id, is_read=False).count()
    return render_template('screen2_dashboard.html', user=current_user, upcoming=upcoming, medications=medications, 
                           unread_msgs=unread_msgs, due_meds=sum(1 for m in medications if not m.taken_today))

@app.route('/appointments', methods=['GET', 'POST'])
@login_required
def appointments():
    if request.method == 'POST':
        doctor = request.form.get('doctor', '').strip()
        date = request.form.get('date', '').strip()
        time = request.form.get('time', '').strip()
        
        if Appointment.query.filter_by(doctor_name=doctor, date=date, time=time).first():
            flash('This time slot is no longer available. Please select a different time.', 'error')
        else:
            db.session.add(Appointment(patient_id=current_user.id, doctor_name=doctor, 
                                      speciality=request.form.get('speciality', 'General'), 
                                      date=date, time=time))
            if safe_commit():
                flash(f'Appointment with {doctor} confirmed for {date} at {time}!', 'success')
        return redirect(url_for('appointments'))

    doctors = User.query.filter_by(role='doctor').all()
    doctors_by_spec = {}
    for d in doctors:
        spec = (d.speciality or 'general').lower()
        if spec not in doctors_by_spec: doctors_by_spec[spec] = []
        doctors_by_spec[spec].append({'initials': f"{d.first_name[0]}{d.last_name[0]}", 'name': f"Dr. {d.first_name} {d.last_name}", 'spec': spec.capitalize(), 'exp': d.experience})
        
    return render_template('screen3_appointments.html', doctors_by_spec=doctors_by_spec, 
                           user_appts=Appointment.query.filter_by(patient_id=current_user.id).order_by(Appointment.date).all())

@app.route('/records', methods=['GET', 'POST'])
@login_required
def records():
    if request.method == 'POST':
        file = request.files.get('document')
        if file and allowed_file(file.filename):
            from werkzeug.utils import secure_filename
            fname = f"{current_user.id}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{secure_filename(file.filename)}"
            path = os.path.join(UPLOAD_FOLDER, fname)
            file.save(path)
            db.session.add(MedicalRecord(patient_id=current_user.id, title=request.form.get('title'), file_name=fname, file_size=format_filesize(os.path.getsize(path))))
            if safe_commit():
                flash(f'"{request.form.get("title")}" uploaded successfully.', 'success')
        else:
            flash('Please select a valid file (PDF or Image).', 'error')
        return redirect(url_for('records'))
    return render_template('screen4_records.html', records=MedicalRecord.query.filter_by(patient_id=current_user.id).order_by(MedicalRecord.upload_date.desc()).all())

@app.route('/appointments/delete/<int:appt_id>', methods=['POST'])
@login_required
def delete_appointment(appt_id):
    appt = Appointment.query.filter_by(id=appt_id, patient_id=current_user.id).first_or_404()
    db.session.delete(appt)
    if safe_commit(): flash('Appointment cancelled.', 'info')
    return redirect(url_for('appointments'))

@app.route('/records/delete/<int:record_id>', methods=['POST'])
@login_required
def delete_record(record_id):
    rec = MedicalRecord.query.filter_by(id=record_id, patient_id=current_user.id).first_or_404()
    fpath = os.path.join(UPLOAD_FOLDER, rec.file_name)
    db.session.delete(rec)
    if safe_commit():
        if os.path.exists(fpath): os.remove(fpath)
        flash('Record deleted.', 'info')
    return redirect(url_for('records'))

@app.route('/records/download/<int:record_id>')
@login_required
def download_record(record_id):
    rec = MedicalRecord.query.filter_by(id=record_id, patient_id=current_user.id).first_or_404()
    return send_from_directory(UPLOAD_FOLDER, rec.file_name, as_attachment=True, download_name=rec.file_name.split('_', 2)[-1])

@app.route('/analytics')
@login_required
def analytics():
    if current_user.role != 'patient': return redirect(url_for('dashboard'))
    meds = Medication.query.filter_by(patient_id=current_user.id).all()
    taken = sum(1 for m in meds if m.taken_today)
    total = len(meds)
    return render_template('screen8_analytics.html', total_appts=Appointment.query.filter_by(patient_id=current_user.id).count(),
                           adherence_pct=round((taken/total*100),1) if total > 0 else 0,
                           total_records=MedicalRecord.query.filter_by(patient_id=current_user.id).count(),
                           taken_count=taken, remaining_count=total-taken)

@app.route('/emergency_card', methods=['GET', 'POST'])
@login_required
def emergency_card():
    if current_user.role != 'patient': return redirect(url_for('dashboard'))
    card = EmergencyCard.query.filter_by(patient_id=current_user.id).first()
    if request.method == 'POST':
        if not card:
            card = EmergencyCard(patient_id=current_user.id)
            db.session.add(card)
        card.blood_type = request.form.get('blood_type')
        card.allergies = request.form.get('allergies')
        card.chronic_conditions = request.form.get('chronic_conditions')
        card.emergency_contact_name = request.form.get('contact_name')
        card.emergency_contact_phone = request.form.get('contact_phone')
        if safe_commit(): flash('Card updated.', 'success')
        return redirect(url_for('emergency_card'))
    return render_template('screen5_emergency.html', card=card)

@app.route('/prescriptions')
@login_required
def prescriptions():
    if current_user.role == 'doctor':
        p = Prescription.query.filter_by(doctor_id=current_user.id).order_by(Prescription.created_at.desc()).all()
        return render_template('screen7_prescriptions.html', prescriptions=p, patients=User.query.filter_by(role='patient').all())
    p = Prescription.query.filter_by(patient_id=current_user.id).order_by(Prescription.created_at.desc()).all()
    return render_template('screen7_prescriptions.html', prescriptions=p)

@app.route('/prescriptions/add', methods=['POST'])
@login_required
def add_prescription():
    if current_user.role == 'doctor':
        db.session.add(Prescription(patient_id=request.form.get('patient_id'), doctor_id=current_user.id,
                                   medication_name=request.form.get('medication_name'), dosage=request.form.get('dosage'),
                                   instructions=request.form.get('instructions')))
        if safe_commit(): flash('Prescription issued successfully.', 'success')
    return redirect(url_for('prescriptions'))

@app.route('/messages')
@login_required
def messages():
    others = User.query.filter_by(role='patient' if current_user.role == 'doctor' else 'doctor').all()
    return render_template('screen6_messages.html', user=current_user, doctors=others)

@app.route('/messages/get/<int:other_id>')
@login_required
def get_messages(other_id):
    msgs = Message.query.filter(((Message.sender_id == current_user.id) & (Message.receiver_id == other_id)) |
                                ((Message.sender_id == other_id) & (Message.receiver_id == current_user.id))).order_by(Message.created_at.asc()).all()
    return jsonify([{'sender_name': f"{m.sender.first_name} {m.sender.last_name}", 'content': m.content, 'time': m.created_at.strftime('%I:%M %p'), 'me': m.sender_id == current_user.id} for m in msgs])

@app.route('/messages/send', methods=['POST'])
@login_required
def send_message():
    data = request.get_json()
    try:
        rid, content = int(data.get('receiver_id')), data.get('content', '').strip()
    except (ValueError, TypeError): return jsonify({'error': 'Invalid data'}), 400
    if not rid or not content: return jsonify({'error': 'Missing content'}), 400
    msg = Message(sender_id=current_user.id, receiver_id=rid, content=content)
    db.session.add(msg)
    if safe_commit(): return jsonify({'status': 'sent', 'time': msg.created_at.strftime('%I:%M %p')})
    return jsonify({'error': 'Database error'}), 500

# --- WebSocket Events ---

@socketio.on('join')
def on_join(data): join_room(data['room'])

@socketio.on('leave')
def on_leave(data): leave_room(data['room'])

@socketio.on('send_message')
def handle_send_message(data):
    sid, rid, content = data['sender_id'], data['receiver_id'], data['content'].strip()
    if content:
        msg = Message(sender_id=sid, receiver_id=rid, content=content)
        db.session.add(msg)
        if safe_commit():
            emit('new_message', {'sender_id': sid, 'sender_name': f"{msg.sender.first_name} {msg.sender.last_name}", 'content': content, 'time': msg.created_at.strftime('%I:%M %p')}, 
                 room=f"room_{min(sid, rid)}_{max(sid, rid)}")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_demo_data()
    socketio.run(app, debug=True)
