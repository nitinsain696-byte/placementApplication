from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from jinja2 import DictLoader
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super_secret_placement_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///placement.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ==========================================
# DATABASE MODELS
# ==========================================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'admin', 'company', 'student'
    status = db.Column(db.String(20), default='approved') # 'pending', 'approved', 'rejected', 'blacklisted'

class StudentProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(20))
    department = db.Column(db.String(50))
    cgpa = db.Column(db.Float)
    resume_link = db.Column(db.String(200))
    user = db.relationship('User', backref=db.backref('student_profile', uselist=False))

class CompanyProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    company_name = db.Column(db.String(100), nullable=False)
    hr_contact_name = db.Column(db.String(100))
    email = db.Column(db.String(100), nullable=False)
    website = db.Column(db.String(100))
    user = db.relationship('User', backref=db.backref('company_profile', uselist=False))

class PlacementDrive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('company_profile.id'), nullable=False)
    job_title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    eligibility = db.Column(db.String(200))
    deadline = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending') # 'pending', 'approved', 'rejected', 'closed'
    company = db.relationship('CompanyProfile', backref=db.backref('drives', lazy=True))

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student_profile.id'), nullable=False)
    drive_id = db.Column(db.Integer, db.ForeignKey('placement_drive.id'), nullable=False)
    status = db.Column(db.String(20), default='Applied') # 'Applied', 'Shortlisted', 'Selected', 'Rejected'
    student = db.relationship('StudentProfile', backref=db.backref('applications', lazy=True))
    drive = db.relationship('PlacementDrive', backref=db.backref('applications', lazy=True))


# ==========================================
# JINJA2 TEMPLATES (Stored in Dictionary for Single-File Execution)
# ==========================================
TEMPLATES = {
    'base.html': '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Placement Portal</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { background-color: #f8f9fa; }
            .navbar { margin-bottom: 20px; }
        </style>
    </head>
    <body>
        <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
            <div class="container">
                <a class="navbar-brand" href="/">Campus Placement Portal</a>
                <div class="collapse navbar-collapse">
                    <ul class="navbar-nav ms-auto">
                        {% if session.get('user_id') %}
                            <li class="nav-item"><span class="nav-link text-light">Welcome, {{ session.get('username') }} ({{ session.get('role').capitalize() }})</span></li>
                            {% if session.get('role') == 'admin' %}
                                <li class="nav-item"><a class="nav-link" href="/admin/dashboard">Dashboard</a></li>
                            {% elif session.get('role') == 'company' %}
                                <li class="nav-item"><a class="nav-link" href="/company/dashboard">Dashboard</a></li>
                            {% elif session.get('role') == 'student' %}
                                <li class="nav-item"><a class="nav-link" href="/student/dashboard">Dashboard</a></li>
                            {% endif %}
                            <li class="nav-item"><a class="nav-link btn btn-danger btn-sm text-white ms-2" href="/logout">Logout</a></li>
                        {% else %}
                            <li class="nav-item"><a class="nav-link" href="/login">Login</a></li>
                            <li class="nav-item"><a class="nav-link" href="/register/student">Student Registration</a></li>
                            <li class="nav-item"><a class="nav-link" href="/register/company">Company Registration</a></li>
                        {% endif %}
                    </ul>
                </div>
            </div>
        </nav>
        <div class="container">
            {% with messages = get_flashed_messages(with_categories=true) %}
                {% if messages %}
                    {% for category, message in messages %}
                        <div class="alert alert-{{ category if category != 'error' else 'danger' }} alert-dismissible fade show">
                            {{ message }}
                        </div>
                    {% endfor %}
                {% endif %}
            {% endwith %}
            {% block content %}{% endblock %}
        </div>
    </body>
    </html>
    ''',
    
    'index.html': '''
    {% extends "base.html" %}
    {% block content %}
    <div class="p-5 mb-4 bg-white rounded-3 shadow-sm text-center">
        <h1 class="display-5 fw-bold">Welcome to the Institute Placement Portal</h1>
        <p class="col-md-8 fs-4 mx-auto">Streamlining campus recruitment for students, companies, and the placement cell.</p>
        {% if not session.get('user_id') %}
            <a href="/login" class="btn btn-primary btn-lg">Login Now</a>
            <a href="/register/student" class="btn btn-outline-secondary btn-lg">Join as Student</a>
        {% endif %}
    </div>
    {% endblock %}
    ''',

    'login.html': '''
    {% extends "base.html" %}
    {% block content %}
    <div class="row justify-content-center">
        <div class="col-md-5">
            <div class="card shadow-sm">
                <div class="card-header bg-primary text-white"><h4>Login</h4></div>
                <div class="card-body">
                    <form method="POST">
                        <div class="mb-3">
                            <label>Username</label>
                            <input type="text" name="username" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label>Password</label>
                            <input type="password" name="password" class="form-control" required>
                        </div>
                        <button type="submit" class="btn btn-primary w-100">Login</button>
                    </form>
                </div>
            </div>
        </div>
    </div>
    {% endblock %}
    ''',

    'register_student.html': '''
    {% extends "base.html" %}
    {% block content %}
    <div class="row justify-content-center">
        <div class="col-md-6">
            <div class="card shadow-sm">
                <div class="card-header bg-success text-white"><h4>Student Registration</h4></div>
                <div class="card-body">
                    <form method="POST">
                        <div class="mb-3"><label>Full Name</label><input type="text" name="name" class="form-control" required></div>
                        <div class="mb-3"><label>Email</label><input type="email" name="email" class="form-control" required></div>
                        <div class="mb-3"><label>Username</label><input type="text" name="username" class="form-control" required></div>
                        <div class="mb-3"><label>Password</label><input type="password" name="password" class="form-control" required></div>
                        <button type="submit" class="btn btn-success w-100">Register</button>
                    </form>
                </div>
            </div>
        </div>
    </div>
    {% endblock %}
    ''',

    'register_company.html': '''
    {% extends "base.html" %}
    {% block content %}
    <div class="row justify-content-center">
        <div class="col-md-6">
            <div class="card shadow-sm">
                <div class="card-header bg-warning text-dark"><h4>Company Registration</h4></div>
                <div class="card-body">
                    <p class="text-muted small">Note: Company accounts require Admin approval before login.</p>
                    <form method="POST">
                        <div class="mb-3"><label>Company Name</label><input type="text" name="company_name" class="form-control" required></div>
                        <div class="mb-3"><label>HR Contact Email</label><input type="email" name="email" class="form-control" required></div>
                        <div class="mb-3"><label>Username</label><input type="text" name="username" class="form-control" required></div>
                        <div class="mb-3"><label>Password</label><input type="password" name="password" class="form-control" required></div>
                        <button type="submit" class="btn btn-warning w-100">Register</button>
                    </form>
                </div>
            </div>
        </div>
    </div>
    {% endblock %}
    ''',

    'admin_dashboard.html': '''
    {% extends "base.html" %}
    {% block content %}
    <h2>Admin Dashboard</h2>
    <div class="row mb-4">
        <div class="col-md-3"><div class="card bg-info text-white text-center p-3"><h5>Students</h5><h3>{{ stats.students }}</h3></div></div>
        <div class="col-md-3"><div class="card bg-warning text-dark text-center p-3"><h5>Companies</h5><h3>{{ stats.companies }}</h3></div></div>
        <div class="col-md-3"><div class="card bg-primary text-white text-center p-3"><h5>Drives</h5><h3>{{ stats.drives }}</h3></div></div>
        <div class="col-md-3"><div class="card bg-success text-white text-center p-3"><h5>Applications</h5><h3>{{ stats.applications }}</h3></div></div>
    </div>
    
    <div class="row">
        <div class="col-md-12 mb-4">
            <div class="card">
                <div class="card-header d-flex justify-content-between align-items-center">
                    <b>Manage Companies</b>
                    <form method="GET" class="d-flex"><input type="text" name="search_company" placeholder="Search Company" class="form-control form-control-sm me-2"><button type="submit" class="btn btn-sm btn-secondary">Search</button></form>
                </div>
                <div class="card-body">
                    <table class="table table-bordered">
                        <tr><th>ID</th><th>Company Name</th><th>Status</th><th>Actions</th></tr>
                        {% for c in companies %}
                        <tr>
                            <td>{{ c.id }}</td><td>{{ c.company_name }}</td>
                            <td><span class="badge bg-{{ 'success' if c.user.status == 'approved' else 'warning' if c.user.status == 'pending' else 'danger' }}">{{ c.user.status.upper() }}</span></td>
                            <td>
                                {% if c.user.status == 'pending' %}
                                <form action="/admin/company/{{ c.user.id }}/approve" method="POST" style="display:inline;"><button class="btn btn-success btn-sm">Approve</button></form>
                                <form action="/admin/company/{{ c.user.id }}/reject" method="POST" style="display:inline;"><button class="btn btn-danger btn-sm">Reject</button></form>
                                {% endif %}
                                {% if c.user.status == 'approved' %}
                                <form action="/admin/user/{{ c.user.id }}/blacklist" method="POST" style="display:inline;"><button class="btn btn-dark btn-sm">Blacklist</button></form>
                                {% endif %}
                            </td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            </div>
        </div>

        <div class="col-md-12 mb-4">
            <div class="card">
                <div class="card-header d-flex justify-content-between align-items-center">
                    <b>Manage Placement Drives</b>
                </div>
                <div class="card-body">
                    <table class="table table-bordered">
                        <tr><th>Job Title</th><th>Company</th><th>Status</th><th>Actions</th></tr>
                        {% for d in drives %}
                        <tr>
                            <td>{{ d.job_title }}</td><td>{{ d.company.company_name }}</td>
                            <td><span class="badge bg-{{ 'success' if d.status == 'approved' else 'warning' if d.status == 'pending' else 'secondary' }}">{{ d.status.upper() }}</span></td>
                            <td>
                                {% if d.status == 'pending' %}
                                <form action="/admin/drive/{{ d.id }}/approve" method="POST" style="display:inline;"><button class="btn btn-success btn-sm">Approve</button></form>
                                <form action="/admin/drive/{{ d.id }}/reject" method="POST" style="display:inline;"><button class="btn btn-danger btn-sm">Reject</button></form>
                                {% endif %}
                            </td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            </div>
        </div>

        <div class="col-md-12 mb-4">
            <div class="card">
                <div class="card-header d-flex justify-content-between align-items-center">
                    <b>Manage Students</b>
                    <form method="GET" class="d-flex"><input type="text" name="search_student" placeholder="Search Student by ID or Name" class="form-control form-control-sm me-2"><button type="submit" class="btn btn-sm btn-secondary">Search</button></form>
                </div>
                <div class="card-body">
                    <table class="table table-bordered">
                        <tr><th>ID</th><th>Name</th><th>Email</th><th>Status</th><th>Actions</th></tr>
                        {% for s in students %}
                        <tr>
                            <td>{{ s.id }}</td><td>{{ s.name }}</td><td>{{ s.email }}</td>
                            <td><span class="badge bg-{{ 'success' if s.user.status == 'approved' else 'danger' }}">{{ s.user.status.upper() }}</span></td>
                            <td>
                                {% if s.user.status != 'blacklisted' %}
                                <form action="/admin/user/{{ s.user.id }}/blacklist" method="POST" style="display:inline;"><button class="btn btn-dark btn-sm">Blacklist</button></form>
                                {% else %}
                                <form action="/admin/company/{{ s.user.id }}/approve" method="POST" style="display:inline;"><button class="btn btn-success btn-sm">Un-Blacklist</button></form>
                                {% endif %}
                            </td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            </div>
        </div>
    </div>
    {% endblock %}
    ''',

    'company_dashboard.html': '''
    {% extends "base.html" %}
    {% block content %}
    <h2>Company Dashboard</h2>
    <div class="card mb-4 shadow-sm">
        <div class="card-body">
            <h5 class="card-title">{{ company.company_name }}</h5>
            <p class="text-muted">HR Contact: {{ company.email }}</p>
            <a href="/company/drive/create" class="btn btn-primary">Create New Placement Drive</a>
        </div>
    </div>

    <h4>Your Placement Drives</h4>
    <div class="row">
        {% for d in drives %}
        <div class="col-md-6 mb-3">
            <div class="card">
                <div class="card-body">
                    <h5>{{ d.job_title }} <span class="badge bg-{{ 'success' if d.status == 'approved' else 'warning' if d.status == 'pending' else 'secondary' }} float-end">{{ d.status.upper() }}</span></h5>
                    <p class="mb-1"><strong>Deadline:</strong> {{ d.deadline }}</p>
                    <p class="mb-2"><strong>Applicants:</strong> {{ d.applications|length }}</p>
                    <a href="/company/drive/{{ d.id }}/applications" class="btn btn-info btn-sm text-white">View Applications</a>
                    {% if d.status != 'closed' %}
                    <form action="/company/drive/{{ d.id }}/close" method="POST" style="display:inline;"><button class="btn btn-danger btn-sm">Close Drive</button></form>
                    {% endif %}
                </div>
            </div>
        </div>
        {% else %}
        <p>No placement drives created yet.</p>
        {% endfor %}
    </div>
    {% endblock %}
    ''',

    'company_create_drive.html': '''
    {% extends "base.html" %}
    {% block content %}
    <div class="card shadow-sm max-w-md mx-auto">
        <div class="card-header bg-primary text-white"><h4>Create Placement Drive</h4></div>
        <div class="card-body">
            <form method="POST">
                <div class="mb-3"><label>Job Title</label><input type="text" name="job_title" class="form-control" required></div>
                <div class="mb-3"><label>Job Description</label><textarea name="description" class="form-control" rows="3" required></textarea></div>
                <div class="mb-3"><label>Eligibility Criteria</label><input type="text" name="eligibility" class="form-control" placeholder="e.g. B.Tech CS > 7.0 CGPA" required></div>
                <div class="mb-3"><label>Application Deadline</label><input type="date" name="deadline" class="form-control" required></div>
                <button type="submit" class="btn btn-primary">Submit for Admin Approval</button>
                <a href="/company/dashboard" class="btn btn-secondary">Cancel</a>
            </form>
        </div>
    </div>
    {% endblock %}
    ''',

    'company_applications.html': '''
    {% extends "base.html" %}
    {% block content %}
    <a href="/company/dashboard" class="btn btn-secondary btn-sm mb-3">&larr; Back to Dashboard</a>
    <h3>Applications for: {{ drive.job_title }}</h3>
    <div class="card shadow-sm">
        <div class="card-body">
            <table class="table table-striped">
                <tr><th>Student Name</th><th>Email</th><th>CGPA</th><th>Resume</th><th>Status</th><th>Update Status</th></tr>
                {% for app in applications %}
                <tr>
                    <td>{{ app.student.name }}</td><td>{{ app.student.email }}</td><td>{{ app.student.cgpa or 'N/A' }}</td>
                    <td><a href="{{ app.student.resume_link }}" target="_blank">View</a></td>
                    <td><strong>{{ app.status }}</strong></td>
                    <td>
                        <form method="POST" action="/company/application/{{ app.id }}/update" class="d-flex">
                            <select name="status" class="form-select form-select-sm me-2">
                                <option value="Applied" {% if app.status == 'Applied' %}selected{% endif %}>Applied</option>
                                <option value="Shortlisted" {% if app.status == 'Shortlisted' %}selected{% endif %}>Shortlisted</option>
                                <option value="Selected" {% if app.status == 'Selected' %}selected{% endif %}>Selected</option>
                                <option value="Rejected" {% if app.status == 'Rejected' %}selected{% endif %}>Rejected</option>
                            </select>
                            <button type="submit" class="btn btn-sm btn-success">Save</button>
                        </form>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="6" class="text-center">No applications yet.</td></tr>
                {% endfor %}
            </table>
        </div>
    </div>
    {% endblock %}
    ''',

    'student_dashboard.html': '''
    {% extends "base.html" %}
    {% block content %}
    <h2>Student Dashboard</h2>
    <div class="card mb-4 shadow-sm">
        <div class="card-body d-flex justify-content-between align-items-center">
            <div>
                <h5 class="card-title">{{ student.name }}</h5>
                <p class="mb-0 text-muted">CGPA: {{ student.cgpa or 'Not updated' }} | Resume: {% if student.resume_link %}<a href="{{ student.resume_link }}" target="_blank">Link</a>{% else %}Not Uploaded{% endif %}</p>
            </div>
            <a href="/student/profile" class="btn btn-outline-primary">Update Profile</a>
        </div>
    </div>

    <h4>Available Placement Drives</h4>
    <div class="row mb-5">
        {% for d in available_drives %}
        <div class="col-md-6 mb-3">
            <div class="card border-primary">
                <div class="card-body">
                    <h5>{{ d.job_title }} <span class="badge bg-primary float-end">{{ d.company.company_name }}</span></h5>
                    <p class="mb-1 text-muted">{{ d.description }}</p>
                    <p class="mb-1"><strong>Eligibility:</strong> {{ d.eligibility }}</p>
                    <p class="mb-2 text-danger"><strong>Deadline:</strong> {{ d.deadline }}</p>
                    <form method="POST" action="/student/apply/{{ d.id }}"><button class="btn btn-success w-100">Apply Now</button></form>
                </div>
            </div>
        </div>
        {% else %}
        <div class="col-12"><p>No open placement drives available right now.</p></div>
        {% endfor %}
    </div>

    <h4>Your Application History</h4>
    <table class="table table-bordered bg-white shadow-sm">
        <tr class="bg-light"><th>Company</th><th>Job Title</th><th>Status</th></tr>
        {% for app in applications %}
        <tr>
            <td>{{ app.drive.company.company_name }}</td>
            <td>{{ app.drive.job_title }}</td>
            <td><span class="badge bg-{{ 'success' if app.status == 'Selected' else 'info' if app.status == 'Shortlisted' else 'secondary' }}">{{ app.status }}</span></td>
        </tr>
        {% else %}
        <tr><td colspan="3" class="text-center">You haven't applied to any drives yet.</td></tr>
        {% endfor %}
    </table>
    {% endblock %}
    ''',

    'student_profile.html': '''
    {% extends "base.html" %}
    {% block content %}
    <div class="card shadow-sm max-w-md mx-auto">
        <div class="card-header bg-primary text-white"><h4>Update Profile</h4></div>
        <div class="card-body">
            <form method="POST">
                <div class="mb-3"><label>Full Name</label><input type="text" name="name" class="form-control" value="{{ student.name }}" required></div>
                <div class="mb-3"><label>Contact Number</label><input type="text" name="contact" class="form-control" value="{{ student.contact or '' }}"></div>
                <div class="mb-3"><label>Department</label><input type="text" name="department" class="form-control" value="{{ student.department or '' }}"></div>
                <div class="mb-3"><label>CGPA</label><input type="number" step="0.01" name="cgpa" class="form-control" value="{{ student.cgpa or '' }}"></div>
                <div class="mb-3">
                    <label>Resume Link (Google Drive/Dropbox)</label>
                    <input type="url" name="resume_link" class="form-control" value="{{ student.resume_link or '' }}" placeholder="https://...">
                    <small class="text-muted">Ensure link is publicly viewable.</small>
                </div>
                <button type="submit" class="btn btn-primary">Save Profile</button>
                <a href="/student/dashboard" class="btn btn-secondary">Cancel</a>
            </form>
        </div>
    </div>
    {% endblock %}
    '''
}

app.jinja_loader = DictLoader(TEMPLATES)


# ==========================================
# HELPER FUNCTIONS
# ==========================================
def login_required(role=None):
    def wrapper(f):
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in first.', 'error')
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash('Unauthorized access.', 'error')
                return redirect(url_for('index'))
            
            user = User.query.get(session['user_id'])
            if user.status == 'blacklisted':
                session.clear()
                flash('Your account has been blacklisted. Contact Admin.', 'error')
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        decorated_function.__name__ = f.__name__
        return decorated_function
    return wrapper

# ==========================================
# ROUTES
# ==========================================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            if user.status == 'pending':
                flash('Your account is pending admin approval.', 'warning')
                return redirect(url_for('login'))
            if user.status == 'rejected' or user.status == 'blacklisted':
                flash('Your account is restricted. Contact admin.', 'error')
                return redirect(url_for('login'))
                
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            
            if user.role == 'admin': return redirect(url_for('admin_dashboard'))
            elif user.role == 'company': return redirect(url_for('company_dashboard'))
            elif user.role == 'student': return redirect(url_for('student_dashboard'))
        else:
            flash('Invalid username or password', 'error')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))

@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        username = request.form['username']
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(request.url)
            
        new_user = User(username=username, password_hash=generate_password_hash(request.form['password']), role='student', status='approved')
        db.session.add(new_user)
        db.session.commit()
        
        student_prof = StudentProfile(user_id=new_user.id, name=request.form['name'], email=request.form['email'])
        db.session.add(student_prof)
        db.session.commit()
        
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register_student.html')

@app.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if request.method == 'POST':
        username = request.form['username']
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(request.url)
            
        # Company registration requires admin approval (status='pending')
        new_user = User(username=username, password_hash=generate_password_hash(request.form['password']), role='company', status='pending')
        db.session.add(new_user)
        db.session.commit()
        
        company_prof = CompanyProfile(user_id=new_user.id, company_name=request.form['company_name'], email=request.form['email'])
        db.session.add(company_prof)
        db.session.commit()
        
        flash('Registration submitted. Please wait for Admin approval before logging in.', 'success')
        return redirect(url_for('login'))
    return render_template('register_company.html')

# --- ADMIN ROUTES ---
@app.route('/admin/dashboard')
@login_required('admin')
def admin_dashboard():
    stats = {
        'students': StudentProfile.query.count(),
        'companies': CompanyProfile.query.count(),
        'drives': PlacementDrive.query.count(),
        'applications': Application.query.count()
    }
    
    # Search logic for companies
    search_company = request.args.get('search_company', '')
    if search_company:
        companies = CompanyProfile.query.filter(CompanyProfile.company_name.ilike(f'%{search_company}%')).all()
    else:
        companies = CompanyProfile.query.all()
        
    # Search logic for students
    search_student = request.args.get('search_student', '')
    if search_student:
        students = StudentProfile.query.filter(
            (StudentProfile.name.ilike(f'%{search_student}%')) | 
            (StudentProfile.id.astype(str) == search_student)
        ).all()
    else:
        students = StudentProfile.query.all()
        
    drives = PlacementDrive.query.order_by(PlacementDrive.id.desc()).all()
    
    return render_template('admin_dashboard.html', stats=stats, companies=companies, students=students, drives=drives)

@app.route('/admin/company/<int:id>/<action>', methods=['POST'])
@login_required('admin')
def admin_action_company(id, action):
    user = User.query.get_or_404(id)
    if action == 'approve': user.status = 'approved'
    elif action == 'reject': user.status = 'rejected'
    db.session.commit()
    flash(f'Company {action}d successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/user/<int:id>/blacklist', methods=['POST'])
@login_required('admin')
def admin_blacklist_user(id):
    user = User.query.get_or_404(id)
    user.status = 'blacklisted'
    db.session.commit()
    flash('User blacklisted successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/drive/<int:id>/<action>', methods=['POST'])
@login_required('admin')
def admin_action_drive(id, action):
    drive = PlacementDrive.query.get_or_404(id)
    if action == 'approve': drive.status = 'approved'
    elif action == 'reject': drive.status = 'rejected'
    db.session.commit()
    flash(f'Placement Drive {action}d successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

# --- COMPANY ROUTES ---
@app.route('/company/dashboard')
@login_required('company')
def company_dashboard():
    company = CompanyProfile.query.filter_by(user_id=session['user_id']).first()
    drives = PlacementDrive.query.filter_by(company_id=company.id).order_by(PlacementDrive.id.desc()).all()
    return render_template('company_dashboard.html', company=company, drives=drives)

@app.route('/company/drive/create', methods=['GET', 'POST'])
@login_required('company')
def company_create_drive():
    if request.method == 'POST':
        company = CompanyProfile.query.filter_by(user_id=session['user_id']).first()
        new_drive = PlacementDrive(
            company_id=company.id,
            job_title=request.form['job_title'],
            description=request.form['description'],
            eligibility=request.form['eligibility'],
            deadline=request.form['deadline'],
            status='pending' # Requires admin approval
        )
        db.session.add(new_drive)
        db.session.commit()
        flash('Placement drive created and sent for admin approval.', 'success')
        return redirect(url_for('company_dashboard'))
    return render_template('company_create_drive.html')

@app.route('/company/drive/<int:id>/close', methods=['POST'])
@login_required('company')
def company_close_drive(id):
    drive = PlacementDrive.query.get_or_404(id)
    company = CompanyProfile.query.filter_by(user_id=session['user_id']).first()
    if drive.company_id == company.id:
        drive.status = 'closed'
        db.session.commit()
        flash('Drive closed.', 'success')
    return redirect(url_for('company_dashboard'))

@app.route('/company/drive/<int:id>/applications')
@login_required('company')
def company_applications(id):
    drive = PlacementDrive.query.get_or_404(id)
    company = CompanyProfile.query.filter_by(user_id=session['user_id']).first()
    if drive.company_id != company.id:
        flash('Unauthorized access.', 'error')
        return redirect(url_for('company_dashboard'))
        
    apps = Application.query.filter_by(drive_id=id).all()
    return render_template('company_applications.html', drive=drive, applications=apps)

@app.route('/company/application/<int:id>/update', methods=['POST'])
@login_required('company')
def company_update_application(id):
    app_record = Application.query.get_or_404(id)
    app_record.status = request.form['status']
    db.session.commit()
    flash('Application status updated.', 'success')
    return redirect(url_for('company_applications', id=app_record.drive_id))

# --- STUDENT ROUTES ---
@app.route('/student/dashboard')
@login_required('student')
def student_dashboard():
    student = StudentProfile.query.filter_by(user_id=session['user_id']).first()
    
    # Get IDs of drives student has already applied to
    applied_drive_ids = [app.drive_id for app in Application.query.filter_by(student_id=student.id).all()]
    
    # Show only approved drives they haven't applied to yet
    available_drives = PlacementDrive.query.filter(
        PlacementDrive.status == 'approved',
        ~PlacementDrive.id.in_(applied_drive_ids if applied_drive_ids else [-1])
    ).all()
    
    applications = Application.query.filter_by(student_id=student.id).all()
    
    return render_template('student_dashboard.html', student=student, available_drives=available_drives, applications=applications)

@app.route('/student/profile', methods=['GET', 'POST'])
@login_required('student')
def student_profile():
    student = StudentProfile.query.filter_by(user_id=session['user_id']).first()
    if request.method == 'POST':
        student.name = request.form['name']
        student.contact = request.form['contact']
        student.department = request.form['department']
        try:
            student.cgpa = float(request.form['cgpa'])
        except ValueError:
            pass
        student.resume_link = request.form['resume_link']
        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('student_dashboard'))
    return render_template('student_profile.html', student=student)

@app.route('/student/apply/<int:drive_id>', methods=['POST'])
@login_required('student')
def student_apply(drive_id):
    student = StudentProfile.query.filter_by(user_id=session['user_id']).first()
    
    # Check if already applied
    existing = Application.query.filter_by(student_id=student.id, drive_id=drive_id).first()
    if existing:
        flash('You have already applied to this drive.', 'warning')
    else:
        new_app = Application(student_id=student.id, drive_id=drive_id, status='Applied')
        db.session.add(new_app)
        db.session.commit()
        flash('Successfully applied to the placement drive.', 'success')
        
    return redirect(url_for('student_dashboard'))

# ==========================================
# INITIALIZATION
# ==========================================

def init_db():
    with app.app_context():
        db.create_all()
        # Programmatically create Admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin', 
                password_hash=generate_password_hash('admin'), 
                role='admin', 
                status='approved'
            )
            db.session.add(admin)
            db.session.commit()
            print("Admin user created programmatically (username: admin, password: admin)")

if __name__ == '__main__':
    # Guarantee Database is Programmatically Created before running (satisfying requirement)
    if not os.path.exists('placement.db'):
        init_db()
    app.run(debug=True)
