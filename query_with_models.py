from models import User, SessionLocal

def query_users_with_models():
    db = SessionLocal()
    try:
        users = db.query(User).all()
        print("All users in the database:")
        print("-" * 50)
        for user in users:
            print(f"ID: {user.id}, Email: {user.email}, Name: {user.name}, Created: {user.created_at}")
    finally:
        db.close()

if __name__ == "__main__":
    query_users_with_models()