from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

# ---------------- User ----------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(10))  # admin / teacher / student
    name = db.Column(db.String(100))
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(200))
    photo = db.Column(db.String(200))

    # Teacher → Subjects (cascade delete)
    subjects = db.relationship(
        "Subject",
        back_populates="teacher",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    # Student → Attendances
    attendances = db.relationship(
        "Attendance",
        back_populates="student",
        cascade="all, delete-orphan"
    )


# ---------------- Subject ----------------
class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    teacher_id = db.Column(db.Integer, db.ForeignKey("user.id"))

    # Teacher relationship
    teacher = db.relationship(
        "User",
        back_populates="subjects"
    )

    # Materials for this subject
    materials = db.relationship(
        "Material",
        back_populates="subject",
        cascade="all, delete"
    )

    # Attendances for this subject
    attendances = db.relationship(
        "Attendance",
        back_populates="subject",
        cascade="all, delete"
    )


# ---------------- Attendance ----------------
class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)

    # Relationships
    student = db.relationship("User", back_populates="attendances")
    subject = db.relationship("Subject", back_populates="attendances")


# ---------------- Material ----------------
class Material(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"))
    title = db.Column(db.String(200))
    file = db.Column(db.String(200))

    # Relationship
    subject = db.relationship("Subject", back_populates="materials")
