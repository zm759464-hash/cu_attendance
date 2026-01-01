from app import app, db
from models import User

with app.app_context():
    users = User.query.all()
    print("ID | Username | Role")
    print("--------------------")
    for u in users:
        print(f"{u.id} | {u.username} | {u.role}")
