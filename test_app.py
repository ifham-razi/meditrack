import pytest
import io
from app import app, db, User, Appointment, MedicalRecord, Message, Prescription

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            
            # Seed a doctor for appointment/messaging tests
            from app import bcrypt
            hashed = bcrypt.generate_password_hash('password').decode('utf-8')
            dr = User(first_name='Sarah', last_name='Smith', email='drsmith@test.com', 
                      password_hash=hashed, role='doctor', speciality='cardiology', experience='16 years')
            db.session.add(dr)
            db.session.commit()
            
        yield client
        
        with app.app_context():
            db.drop_all()

# TC1: Patient Registration — Valid
def test_registration_valid(client):
    rv = client.post('/signup', data={
        'first_name': 'Test',
        'last_name': 'User',
        'email': 'newuser@test.com',
        'password': 'password',
        'role': 'patient'
    }, follow_redirects=True)
    assert b'Upcoming Appointments' in rv.data  # Redirects to dashboard

# TC2: Patient Registration — Duplicate Email
def test_registration_duplicate_email(client):
    client.post('/signup', data={
        'first_name': 'Test',
        'last_name': 'User',
        'email': 'dup@test.com',
        'password': 'password',
        'role': 'patient'
    })
    client.get('/logout')
    rv = client.post('/signup', data={
        'first_name': 'Test2',
        'last_name': 'User2',
        'email': 'dup@test.com',
        'password': 'password',
        'role': 'patient'
    }, follow_redirects=True)
    assert b'An account with that email already exists' in rv.data

# TC3: Login — Valid Credentials
def test_login_valid(client):
    client.post('/signup', data={
        'first_name': 'Test',
        'last_name': 'User',
        'email': 'login@test.com',
        'password': 'password',
        'role': 'patient'
    })
    client.get('/logout')
    rv = client.post('/login', data={
        'email': 'login@test.com',
        'password': 'password'
    }, follow_redirects=True)
    assert b'Dashboard' in rv.data

# TC4: Login — Invalid Password
def test_login_invalid_password(client):
    client.post('/signup', data={
        'first_name': 'Test',
        'last_name': 'User',
        'email': 'invalid@test.com',
        'password': 'password',
        'role': 'patient'
    })
    client.get('/logout')
    rv = client.post('/login', data={
        'email': 'invalid@test.com',
        'password': 'wrongpassword'
    }, follow_redirects=True)
    assert b'Invalid email or password' in rv.data

# TC5: Login — Account Locked
def test_login_account_locked(client):
    client.post('/signup', data={
        'first_name': 'Test',
        'last_name': 'User',
        'email': 'lock@test.com',
        'password': 'password',
        'role': 'patient'
    })
    client.get('/logout')
    for _ in range(5):
        client.post('/login', data={'email': 'lock@test.com', 'password': 'wrongpassword'})
    
    rv = client.post('/login', data={'email': 'lock@test.com', 'password': 'password'}, follow_redirects=True)
    assert b'Account locked due to multiple failed login attempts' in rv.data

# Helper to login a test user
def login_test_user(client):
    client.post('/signup', data={
        'first_name': 'Test',
        'last_name': 'User',
        'email': 'patient@test.com',
        'password': 'password',
        'role': 'patient'
    })

# TC6: Book Appointment — Valid Slot
def test_book_appointment_valid(client):
    login_test_user(client)
    rv = client.post('/appointments', data={
        'doctor': 'Dr. Sarah Smith',
        'speciality': 'Cardiology',
        'date': '2026-05-01',
        'time': '9:00 AM'
    }, follow_redirects=True)
    assert b'Appointment with Dr. Sarah Smith confirmed' in rv.data

# TC7: Book Appointment — Unavailable Slot
def test_book_appointment_unavailable(client):
    login_test_user(client)
    client.post('/appointments', data={
        'doctor': 'Dr. Sarah Smith',
        'speciality': 'Cardiology',
        'date': '2026-05-01',
        'time': '11:00 AM'
    })
    rv = client.post('/appointments', data={
        'doctor': 'Dr. Sarah Smith',
        'speciality': 'Cardiology',
        'date': '2026-05-01',
        'time': '11:00 AM'
    }, follow_redirects=True)
    assert b'This time slot is no longer available' in rv.data

# TC8: Upload Record — Valid PDF
def test_upload_record_valid_pdf(client):
    login_test_user(client)
    data = {
        'title': 'Test Record',
        'document': (io.BytesIO(b"fake pdf content"), 'test.pdf')
    }
    rv = client.post('/records', data=data, content_type='multipart/form-data', follow_redirects=True)
    assert b'uploaded successfully' in rv.data
    
# TC9: Upload Record — Invalid Format
def test_upload_record_invalid_format(client):
    login_test_user(client)
    data = {
        'title': 'Bad Record',
        'document': (io.BytesIO(b"fake exe content"), 'test.exe')
    }
    rv = client.post('/records', data=data, content_type='multipart/form-data', follow_redirects=True)
    assert b'Please select a valid file' in rv.data

# TC10: Send Message — Non-empty
def test_send_message_valid(client):
    login_test_user(client)
    with app.app_context():
        dr = User.query.filter_by(email='drsmith@test.com').first()
        dr_id = dr.id
    
    rv = client.post('/messages/send', json={
        'receiver_id': dr_id,
        'content': 'Hello Doctor'
    })
    assert rv.status_code == 200
    assert rv.json['status'] == 'sent'

# TC11: Send Message — Empty Input
def test_send_message_empty(client):
    login_test_user(client)
    with app.app_context():
        dr = User.query.filter_by(email='drsmith@test.com').first()
        dr_id = dr.id
    
    rv = client.post('/messages/send', json={
        'receiver_id': dr_id,
        'content': ''
    })
    assert rv.status_code == 400
    assert 'error' in rv.json

# TC12: Search Records (Frontend behavior verified implicitly via backend data availability)
def test_search_records_view_available(client):
    login_test_user(client)
    rv = client.get('/records')
    # Ensures search input is present in the template
    assert b'id="searchInput"' in rv.data

# ── ITERATION 3 NEW TESTS ─────────────────

# TC13: BVA - Exactly 4 failed attempts (should NOT lock)
def test_login_bva_below_limit(client):
    client.post('/signup', data={
        'first_name': 'BVA', 'last_name': 'Test', 'email': 'bva4@test.com',
        'password': 'password', 'role': 'patient'
    })
    client.get('/logout')
    for _ in range(4):
        client.post('/login', data={'email': 'bva4@test.com', 'password': 'wrong'})
    
    rv = client.post('/login', data={'email': 'bva4@test.com', 'password': 'password'}, follow_redirects=True)
    assert b'Dashboard' in rv.data

# TC14: Prescription - Add by Doctor
def test_add_prescription_doctor(client):
    # Register a patient
    client.post('/signup', data={
        'first_name': 'Patient', 'last_name': 'Doe', 'email': 'pat@test.com',
        'password': 'password', 'role': 'patient'
    })
    client.get('/logout')
    
    # Login as doctor (seeded in fixture)
    client.post('/login', data={'email': 'drsmith@test.com', 'password': 'password'})
    
    with app.app_context():
        pat = User.query.filter_by(email='pat@test.com').first()
        pat_id = pat.id
        
    rv = client.post('/prescriptions/add', data={
        'patient_id': pat_id,
        'medication_name': 'Amoxicillin',
        'dosage': '500mg',
        'instructions': 'Twice daily'
    }, follow_redirects=True)
    
    assert b'Prescription issued successfully' in rv.data
    assert b'Amoxicillin' in rv.data

# TC15: Prescription - View by Patient
def test_view_prescription_patient(client):
    # Setup: Doctor issues prescription
    login_test_user(client) # Register patient@test.com
    client.get('/logout')
    
    client.post('/login', data={'email': 'drsmith@test.com', 'password': 'password'})
    with app.app_context():
        pat = User.query.filter_by(email='patient@test.com').first()
        pat_id = pat.id
    
    client.post('/prescriptions/add', data={
        'patient_id': pat_id,
        'medication_name': 'TestMeds',
        'dosage': '10mg',
        'instructions': 'Daily'
    })
    client.get('/logout')
    
    # Patient logs in
    client.post('/login', data={'email': 'patient@test.com', 'password': 'password'})
    rv = client.get('/prescriptions')
    assert b'TestMeds' in rv.data
    assert b'Dr. Sarah Smith' in rv.data

# TC16: Analytics - View Access
def test_analytics_access(client):
    login_test_user(client)
    rv = client.get('/analytics')
    assert b'Health Insights' in rv.data
    assert b'Medication Adherence' in rv.data
