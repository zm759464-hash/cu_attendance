from flask import Flask, render_template, redirect, request, send_from_directory, url_for
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Subject, Attendance, Material
from datetime import datetime, time
from datetime import datetime, date
from datetime import date, datetime
import pandas as pd
import os, re, math
import matplotlib.pyplot as plt
import io, base64
import pytz
from math import radians, sin, cos, sqrt, atan2
# ---------------- CONFIG ----------------
app = Flask(__name__)
app.secret_key = "cu_attendance_secret"

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static/uploads")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

# ---------------- LOGIN ----------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------- UTILS ----------------
def valid_password(pw):
    return (
        8 <= len(pw) <= 16 and
        re.search(r"[A-Z]", pw) and
        re.search(r"[0-9]", pw) and
        re.search(r"[@$!%*#?&]", pw)
    )

mm_tz = pytz.timezone("Asia/Yangon")

def school_time_allowed():
    now = datetime.now(mm_tz).time()

    morning_start = time(8, 30)
    morning_end   = time(12, 0)

    afternoon_start = time(13, 0)
    afternoon_end   = time(16, 30)

    return (
        morning_start <= now <= morning_end
        or
        afternoon_start <= now <= afternoon_end
    )

# School Location
SCHOOL_LAT = 20.8701570
SCHOOL_LON = 95.9200889
RADIUS_KM = 0.10

def distance_km(lat1, lon1, lat2, lon2):
    R = 6371  # Earth radius (km)

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = sin(dlat / 2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c

# ---------------- ROUTES ----------------
@app.route("/", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            login_user(user)
            return redirect("/dashboard")
        else:
            # Generic error message (no clue if username or password is wrong)
            error = "Invalid credentials. Please try again."

    return render_template("login.html", error=error)


@app.route("/register", methods=["GET","POST"])
def register():
    error = None
    if request.method == "POST":
        pw = request.form["password"]

        if not valid_password(pw):
            error = "Password must include Capital, Number, Special char (8-16)"
            return render_template("register.html", error=error)

        if User.query.filter_by(username=request.form["username"]).first():
            error = "Student ID already exists"
            return render_template("register.html", error=error)

        photo = request.files["photo"]
        photo_path = os.path.join("static/uploads", photo.filename)
        photo.save(photo_path)

        user = User(
            role="student",
            username=request.form["username"],
            name=request.form["name"],
            password=generate_password_hash(pw),
            photo=photo_path
        )
        db.session.add(user)
        db.session.commit()
        return redirect("/")

    return render_template("register.html")


@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "student":
        subjects = Subject.query.all()
        subject_ids = [s.id for s in subjects]
        materials = Material.query.filter(Material.subject_id.in_(subject_ids)).all()
        return render_template("student_dashboard.html", subjects=subjects, materials=materials)

    elif current_user.role == "teacher":
        subjects = Subject.query.filter_by(teacher_id=current_user.id).all()
        selected_subject_id = request.args.get("subject_id", type=int)
        if selected_subject_id:
            materials = Material.query.filter_by(subject_id=selected_subject_id).all()
            selected_subject = Subject.query.get(selected_subject_id)
        else:
            materials = Material.query.filter(Material.subject_id.in_([s.id for s in subjects])).all()
            selected_subject = None

        return render_template(
            "teacher_dashboard.html",
            subjects=subjects,
            materials=materials,
            selected_subject=selected_subject
        )

    elif current_user.role == "admin":
        users = User.query.all()
        return render_template("admin_dashboard.html", users=users)
    

@app.route("/student_dashboard")
@login_required
def student_dashboard():
    if current_user.role != "student":
        return "Unauthorized"

    # Student အနေနဲ့ teacher တင်ထားတဲ့ materials အကုန်ကို ကြည့်နိုင်ရန်
    subjects = Subject.query.all()  # အားလုံး subject
    materials = Material.query.all()  # အားလုံး material

    return render_template(
        "student_dashboard.html",
        subjects=subjects,
        materials=materials
    )

    # Edit Material
# ---------------- Edit Material route ----------------
# ---------------- Edit Material route ----------------
@app.route("/edit_material/<int:material_id>", methods=["GET", "POST"])
@login_required
def edit_material(material_id):
    if current_user.role != "teacher":
        return "Unauthorized"

    material = Material.query.get_or_404(material_id)
    subject = Subject.query.get(material.subject_id)
    if subject.teacher_id != current_user.id:
        return "Unauthorized"

    if request.method == "POST":
        # Update title
        material.title = request.form["title"]

        # Update file if new file uploaded
        f = request.files.get("file")
        if f:
            # Delete old file
            old_file_path = os.path.join(BASE_DIR, "static", material.file)
            if os.path.exists(old_file_path):
                os.remove(old_file_path)

            # Save new file
            filename = f.filename
            upload_folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(upload_folder, exist_ok=True)
            f.save(os.path.join(upload_folder, filename))

            # Save relative path for DB
            material.file = f"uploads/{filename}"

        db.session.commit()
        return redirect(url_for("dashboard"))

    return render_template("edit_material.html", material=material)

# Delete Material
@app.route("/delete_material/<int:material_id>")
@login_required
def delete_material(material_id):
    if current_user.role != "teacher":
        return "Unauthorized"

    material = Material.query.get_or_404(material_id)
    subject = Subject.query.get(material.subject_id)
    if subject.teacher_id != current_user.id:
        return "Unauthorized"

    # Delete file from disk
    if material.file and os.path.exists(material.file):
        os.remove(material.file)
    db.session.delete(material)
    db.session.commit()
    return redirect(url_for("dashboard"))

@app.route("/edit_subject/<int:subject_id>", methods=["GET", "POST"])
@login_required
def edit_subject(subject_id):
    if current_user.role != "teacher":
        return "Unauthorized"

    subject = Subject.query.get_or_404(subject_id)
    if subject.teacher_id != current_user.id:
        return "Unauthorized"

    if request.method == "POST":
        subject.name = request.form["name"]
        db.session.commit()
        return redirect(url_for("dashboard"))

    return render_template("edit_subject.html", subject=subject)

@app.route("/delete_subject/<int:subject_id>")
@login_required
def delete_subject(subject_id):
    if current_user.role != "teacher":
        return "Unauthorized"

    subject = Subject.query.get_or_404(subject_id)
    if subject.teacher_id != current_user.id:
        return "Unauthorized"

    # Delete all materials for this subject
    materials = Material.query.filter_by(subject_id=subject.id).all()
    for m in materials:
        if m.file and os.path.exists(m.file):
            os.remove(m.file)
        db.session.delete(m)

    # Delete all attendance records
    Attendance.query.filter_by(subject_id=subject.id).delete()

    # Delete subject itself
    db.session.delete(subject)
    db.session.commit()
    return redirect(url_for("dashboard"))


# ---------------- Student Attendance ----------------

@app.route("/mark_attendance", methods=["POST"])
@login_required
def mark_attendance():
    if current_user.role != "student":
        return "Unauthorized"

    if not school_time_allowed():
        return "❌ Attendance allowed only during school time"

    data = request.json
    lat = float(data["lat"])
    lon = float(data["lon"])

    d = distance_km(lat, lon, SCHOOL_LAT, SCHOOL_LON)

    print("Student Location:", lat, lon)
    print("School Location:", SCHOOL_LAT, SCHOOL_LON)
    print("Distance (km):", d)

    if d > RADIUS_KM:
        return f"❌ Outside School Location ({round(d,2)} km away)"

    today = datetime.utcnow().date()

    already = Attendance.query.filter_by(
        student_id=current_user.id,
        subject_id=data["subject_id"],
        date=today
    ).first()

    if already:
        return "⚠️ Attendance already marked today"

    att = Attendance(
        student_id=current_user.id,
        subject_id=data["subject_id"]
    )
    db.session.add(att)
    db.session.commit()

    return "✅ Attendance Marked Successfully"



# ---------------- Teacher Routes ----------------
@app.route("/add_subject", methods=["POST"])
@login_required
def add_subject():
    if current_user.role != "teacher":
        return "Unauthorized"
    name = request.form["name"]
    subject = Subject(name=name, teacher_id=current_user.id)
    db.session.add(subject)
    db.session.commit()
    return redirect("/dashboard")

# Upload Material route
@app.route("/upload_material", methods=["POST"])
@login_required
def upload_material():
    if current_user.role != "teacher":
        return "Unauthorized"

    f = request.files.get("file")
    if not f:
        return "No file uploaded"

    # Save file to UPLOAD_FOLDER
    upload_folder = app.config.get("UPLOAD_FOLDER", "static/uploads")
    os.makedirs(upload_folder, exist_ok=True)

    filename = f.filename
    file_path = os.path.join(upload_folder, filename)
    f.save(file_path)

    # Save relative path in DB
    material = Material(
        subject_id=request.form["subject_id"],
        title=request.form["title"],
        file=f"uploads/{filename}"  # relative path
    )
    db.session.add(material)
    db.session.commit()

    return redirect("/dashboard")



@app.route("/attendance/<int:subject_id>")
@login_required
def view_attendance(subject_id):
    records = Attendance.query.filter_by(subject_id=subject_id).all()
    return render_template("attendance_view.html", records=records)

@app.route("/export_excel/<int:subject_id>")
@login_required
def export_excel(subject_id):
    records = Attendance.query.filter_by(subject_id=subject_id).all()

    df = pd.DataFrame([{
        "Student ID": r.student_id,
        "Username": r.student.username if r.student else "",
        "Full Name": r.student.name if r.student else "",
        "Date": r.date.strftime("%Y-%m-%d") if r.date else "",
        "Time": r.time.strftime("%H:%M:%S") if r.time else ""
    } for r in records])

    file_name = "attendance.xlsx"
    df.to_excel(file_name, index=False)
    return send_from_directory(".", file_name, as_attachment=True)


@app.route("/attendance_report/<int:subject_id>")
@login_required
def attendance_report(subject_id):
    records = Attendance.query.filter_by(subject_id=subject_id).all()
    counts = {}
    for r in records:
        day = r.date.strftime("%Y-%m-%d")
        counts[day] = counts.get(day,0)+1
    days = list(counts.keys())
    attendances = list(counts.values())

    plt.figure(figsize=(10,5))
    plt.bar(days, attendances, color='skyblue')
    plt.xlabel("Date")
    plt.ylabel("Number of Students Present")
    plt.title(f"Attendance History for Subject ID: {subject_id}")
    plt.xticks(rotation=45)

    img = io.BytesIO()
    plt.tight_layout()
    plt.savefig(img, format='png')
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode()
    plt.close()
    return f'<h2>Attendance Report</h2><img src="data:image/png;base64,{plot_url}"><br><a href="/dashboard">Back</a>'

# ---------------- Admin Routes ----------------
@app.route("/add_user", methods=["POST"])
@login_required
def add_user():
    if current_user.role != "admin":
        return "Unauthorized"

    role = request.form["role"]
    username = request.form["username"]
    name = request.form["name"]
    pw = request.form["password"]
    photo_file = request.files.get("photo")
    photo_path = ""
    if photo_file:
        photo_path = os.path.join("static/uploads", photo_file.filename)
        photo_file.save(photo_path)

    user = User(
        role=role,
        username=username,
        name=name,
        password=generate_password_hash(pw),
        photo=photo_path
    )
    db.session.add(user)
    db.session.commit()
    return redirect(url_for("dashboard"))

@app.route("/edit_user/<int:user_id>", methods=["GET","POST"])
@login_required
def edit_user(user_id):
    if current_user.role != "admin":
        return "Unauthorized"

    user = User.query.get_or_404(user_id)
    if request.method == "POST":
        user.role = request.form["role"]
        user.username = request.form["username"]
        user.name = request.form["name"]
        pw = request.form.get("password")
        if pw:
            user.password = generate_password_hash(pw)

        photo_file = request.files.get("photo")
        if photo_file:
            if user.photo:
                old_path = os.path.join(BASE_DIR, user.photo)
                if os.path.exists(old_path):
                    os.remove(old_path)

            upload_folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(upload_folder, exist_ok=True)
            filename = photo_file.filename
            photo_file.save(os.path.join(upload_folder, filename))
            user.photo = f"uploads/{filename}"

        db.session.commit()
        return redirect(url_for("dashboard"))

    return render_template("edit_user.html", user=user)


@app.route("/delete_user/<int:user_id>")
@login_required
def delete_user(user_id):
    if current_user.role != "admin":
        return "Unauthorized"

    user = User.query.get_or_404(user_id)

    if user.role == "teacher":

        subjects = Subject.query.filter_by(teacher_id=user.id).all()

        for subject in subjects:

            # 🔥 DELETE MATERIALS (REAL FIX)
            materials = Material.query.filter_by(subject_id=subject.id).all()
            for m in materials:
                if m.file and os.path.exists(m.file):
                    os.remove(m.file)
                db.session.delete(m)

            # 🔥 DELETE ATTENDANCE
            Attendance.query.filter_by(subject_id=subject.id).delete()

            # 🔥 DELETE SUBJECT
            db.session.delete(subject)

    # DELETE USER PHOTO
    if user.photo and os.path.exists(user.photo):
        os.remove(user.photo)

    # DELETE USER
    db.session.delete(user)
    db.session.commit()

    return redirect(url_for("dashboard"))



@app.route("/admin/change_password", methods=["GET", "POST"])
@login_required
def admin_change_password():
    if current_user.role != "admin":
        return "Unauthorized"

    error = None

    if request.method == "POST":
        old_pw = request.form["old_password"]
        new_pw = request.form["new_password"]
        confirm_pw = request.form["confirm_password"]

        # Check old password
        if not check_password_hash(current_user.password, old_pw):
            error = "❌ Old password incorrect"
            return render_template("admin_change_password.html", error=error)

        # Confirm password
        if new_pw != confirm_pw:
            error = "❌ Passwords do not match"
            return render_template("admin_change_password.html", error=error)

        # Validate password strength
        if not valid_password(new_pw):
            error = "❌ Password must include Capital, Number, Special char (8–16)"
            return render_template("admin_change_password.html", error=error)

        # Update password
        current_user.password = generate_password_hash(new_pw)
        db.session.commit()

        # Logout and redirect to login with success message
        logout_user()
        return redirect(url_for("login", success="Password updated successfully. Please login again."))

    return render_template("admin_change_password.html")

# ---------------- Change Password (Student / Teacher / Admin) ----------------
@app.route("/change_password", methods=["GET", "POST"])
@login_required
def change_password():
    error = None

    if request.method == "POST":
        old_pw = request.form["old_password"]
        new_pw = request.form["new_password"]
        confirm_pw = request.form["confirm_password"]

        # Check old password
        if not check_password_hash(current_user.password, old_pw):
            error = "❌ Old password incorrect"
            return render_template("change_password.html", error=error)

        # Confirm password
        if new_pw != confirm_pw:
            error = "❌ Passwords do not match"
            return render_template("change_password.html", error=error)

        # Validate password strength
        if not valid_password(new_pw):
            error = "❌ Password must include Capital, Number, Special char (8–16)"
            return render_template("change_password.html", error=error)

        # Update password
        current_user.password = generate_password_hash(new_pw)
        db.session.commit()

        # Logout and redirect to login with success message
        logout_user()
        return redirect(url_for("login", success="✅ Password updated successfully. Please login again."))

    return render_template("change_password.html")

@app.route("/change_profile", methods=["GET", "POST"])
@login_required
def change_profile():
    error = None

    if request.method == "POST":
        name = request.form.get("name")
        username = request.form.get("username")

        if not name or not username:
            error = "Name and Username are required"
            return render_template("change_profile.html", user=current_user, error=error)

        current_user.name = name
        current_user.username = username

        # Update photo if uploaded
        photo_file = request.files.get("photo")
        if photo_file:
            upload_folder = app.config["UPLOAD_FOLDER"]
            os.makedirs(upload_folder, exist_ok=True)
            filename = photo_file.filename
            photo_path = os.path.join(upload_folder, filename)
            photo_file.save(photo_path)

            # Delete old photo safely
            if current_user.photo:
                old_photo_path = os.path.join(BASE_DIR, current_user.photo)
                if os.path.exists(old_photo_path):
                    try:
                        os.remove(old_photo_path)
                    except:
                        pass

            # Save relative path only
            current_user.photo = f"uploads/{filename}"

        db.session.commit()
        return redirect("/dashboard")

    return render_template("change_profile.html", user=current_user, error=error)




# ---------------- Download Material ----------------
@app.route("/download/<filename>")
@login_required
def download(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=True)


# ---------------- Logout ----------------
@app.route("/logout")
def logout():
    logout_user()
    return redirect("/")

# ---------------- RUN ----------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()

        # ---------------- Auto Admin Create ----------------
        if not User.query.filter_by(role="admin").first():
            admin = User(
                role="admin",
                username="admin",
                name="Admin User",
                password=generate_password_hash("Admin@123"),
                photo=""
            )
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin created: username=admin, password=Admin@123")

    app.run(host="0.0.0.0", port=5000, debug=True)