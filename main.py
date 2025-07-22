from starlette.middleware.sessions import SessionMiddleware
import os
from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from authlib.integrations.starlette_client import OAuth
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from models import User, SessionLocal, create_db
from auth import create_access_token

load_dotenv()
create_db()  # Ensure DB and table are ready

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="!secret")  # Use a random string here for secret_key


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- OAuth Configuration ---
oauth = OAuth()
oauth.register(
    name='google',
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

@app.get("/")
async def root():
    return {"message": "Go to /login/google to log in."}

@app.get("/login/google")
async def login_google(request: Request):
    redirect_uri = request.url_for('auth_google')
    return await oauth.google.authorize_redirect(request, redirect_uri)

@app.get("/auth/google")
async def auth_google(request: Request, db: Session = Depends(get_db)):
    token = await oauth.google.authorize_access_token(request)
    resp = await oauth.google.get('userinfo', token=token)
    user_info = resp.json()

    user = db.query(User).filter(User.email == user_info["email"]).first()
    if not user:
        user = User(email=user_info["email"], name=user_info.get("name", ""), provider="google")
        db.add(user)
        db.commit()
        db.refresh(user)
    access_token = create_access_token({"sub": user.email, "id": user.id})
    return JSONResponse({
        "access_token": access_token,
        "token_type": "bearer",
        "user": {"email": user.email, "name": user.name}
    })
