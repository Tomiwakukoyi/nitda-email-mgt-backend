from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from models import User, get_db
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

# Load environment variables first
load_dotenv()

# Create FastAPI app
app = FastAPI(title="OAuth 2.0 Google Authentication API")

# Add CORS middleware if needed
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Session middleware
app.add_middleware(SessionMiddleware, secret_key=os.getenv('SECRET_KEY'))

# OAuth setup
oauth = OAuth()
oauth.register(
    name='google',
    client_id=os.getenv('GOOGLE_CLIENT_ID'),
    client_secret=os.getenv('GOOGLE_CLIENT_SECRET'),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile https://www.googleapis.com/auth/gmail.readonly'
    }
)
# Auth endpoints
@app.get("/auth/login")
async def login(request: Request):
    """Initiate Google OAuth login"""
    redirect_uri = request.url_for('auth_callback')
    print("Redirect URI being used:", redirect_uri)
    return await oauth.google.authorize_redirect(request, redirect_uri)

@app.get("/auth/callback")
async def auth_callback(request: Request, db: Session = Depends(get_db)):
    """Handle Google OAuth callback"""
    try:
        token = await oauth.google.authorize_access_token(request)
        
        # Try to get user info from token first
        user_info = token.get('userinfo')
        
        # If not in token, fetch it manually
        if not user_info:
            resp = await oauth.google.get('userinfo', token=token)
            user_info = resp.json()

        if not user_info:
            raise HTTPException(status_code=400, detail="Failed to get user info")

        # Check if user exists
        existing_user = db.query(User).filter(User.email == user_info['email']).first()

        if not existing_user:
            # Create new user (sign up)
            new_user = User(
                email=user_info['email'],
                name=user_info['name'],
                google_id=user_info['sub']
            )
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            user_data = new_user
            is_new_user = True
        else:
            # Existing user (sign in)
            user_data = existing_user
            is_new_user = False

        # Store user in session
        request.session['user'] = {
            'id': user_data.id,
            'email': user_data.email,
            'name': user_data.name,
            'google_id': user_data.google_id,
            'access_token': token['access_token'],
            'refresh_token': token.get('refresh_token')
        }

        return JSONResponse({
            "success": True,
            "message": "Successfully authenticated",
            "user": {
                "id": user_data.id,
                "email": user_data.email,
                "name": user_data.name
            },
            "is_new_user": is_new_user
        })

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")

@app.post("/auth/logout")
@app.get("/auth/logout")
async def logout(request: Request):
    """Logout user"""
    request.session.pop('user', None)
    return JSONResponse({"success": True, "message": "Successfully logged out"})

@app.get("/auth/me")
async def get_current_user(request: Request):
    """Get current authenticated user"""
    user = request.session.get('user')
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return JSONResponse({"user": user})

@app.get("/auth/status")
async def auth_status(request: Request):
    """Check authentication status"""
    user = request.session.get('user')
    return JSONResponse({
        "authenticated": user is not None,
        "user": user if user else None
    })

# User management endpoints
@app.get("/users/profile")
async def get_profile(request: Request, db: Session = Depends(get_db)):
    """Get user profile with full details"""
    session_user = request.session.get('user')
    if not session_user:
        raise HTTPException(status_code=401, detail="Not authenticated")

    user = db.query(User).filter(User.id == session_user['id']).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return JSONResponse({
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "google_id": user.google_id,
        "created_at": user.created_at.isoformat()
    })

@app.get("/users/all")
async def get_all_users(db: Session = Depends(get_db)):
    """Get all users (admin endpoint)"""
    users = db.query(User).all()
    return JSONResponse({
        "users": [
            {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "created_at": user.created_at.isoformat()
            }
            for user in users
        ]
    })

# Health check
@app.get("/health")
async def health_check():
    return JSONResponse({"status": "healthy"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)