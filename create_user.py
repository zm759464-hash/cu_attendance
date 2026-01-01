from app import app
from models import db, User

with app.app_context():
    student = User(
        role="student",
        name="Zar Ni Maung",
        username="stu001",
        password="123456"
    )

    teacher = User(
        role="teacher",
        name="U Aung Min",
        username="tea001",
        password="123456"
    )

    db.session.add_all([student, teacher])
    db.session.commit()
    print("Users created successfully")
