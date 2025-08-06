from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from models import User, get_db
from aiCLassifier import EmailClassifier
from email_forwarding import forward_classified_email, get_destination_for_category
from supabase import create_client, Client
import os
from dotenv import load_dotenv
from datetime import datetime
import threading
import time
import requests
import base64
import uvicorn
from pydantic import BaseModel

class EmailSample(BaseModel):
    subject: str = ""
    body: str = ""
    sender: str = ""

# Load environment variables
load_dotenv()

app = FastAPI(title="AI-Based Email Management System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(SessionMiddleware, secret_key=os.getenv('SECRET_KEY'))

# OAuth setup with Gmail API scopes
oauth = OAuth()
oauth.register(
    name='google',
    client_id=os.getenv('GOOGLE_CLIENT_ID'),
    client_secret=os.getenv('GOOGLE_CLIENT_SECRET'),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.send'
    }
)

supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(supabase_url, supabase_key)

def log_email_to_supabase(
    user_email: str,
    subject: str,
    sender: str,
    body: str,
    received_at: str,
    to: str
):
    """Log email processing to Supabase"""
    try:
        data = {
            "subject": subject,
            "sender": sender,
            "body": body[:1000],  # Limit body length
            "received_at": received_at,
            "to": to
        }
        print("Logging to Supabase:", data)
        result = supabase.table("email_logs").insert(data).execute()
        print(f"📊 Logged to Supabase: {subject[:30]}...")
        print("Supabase insert result:", result)
        return True
        
    except Exception as e:
        print(f"❌ Failed to log to Supabase: {e}")
        return False
# Global variables for auto-forwarding
auto_forwarding_status = {}
auto_forwarding_threads = {}
processed_email_ids = set()

def get_current_user(request: Request):
    user = request.session.get('user')
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user

def fetch_new_emails(access_token: str, max_results: int = 10):
    """Fetch new emails from Gmail API"""
    try:
        # Get list of messages
        url = f'https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults={max_results}&q=is:unread'
        headers = {'Authorization': f'Bearer {access_token}'}
        
        response = requests.get(url, headers=headers, timeout=30)
        
        if response.status_code != 200:
            print(f"❌ Failed to fetch message list: {response.status_code} {response.text}")
            return []
        
        messages_data = response.json()
        messages = messages_data.get('messages', [])
        
        emails = []
        for message in messages:
            message_id = message['id']
            
            # Skip if already processed
            if message_id in processed_email_ids:
                continue
            
            # Get full message details
            msg_url = f'https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}'
            msg_response = requests.get(msg_url, headers=headers, timeout=30)
            
            if msg_response.status_code == 200:
                msg_data = msg_response.json()
                
                # Extract email details
                payload = msg_data.get('payload', {})
                headers_list = payload.get('headers', [])
                
                # Get subject, from, and body
                subject = next((h['value'] for h in headers_list if h['name'] == 'Subject'), 'No Subject')
                sender = next((h['value'] for h in headers_list if h['name'] == 'From'), 'Unknown Sender')
                
                # Extract body (simplified - gets first text/plain part)
                body = extract_email_body(payload)
                
                emails.append({
                    'id': message_id,
                    'subject': subject,
                    'sender': sender,
                    'body': body
                })
                
                # Mark as processed
                processed_email_ids.add(message_id)
        
        return emails
        
    except Exception as e:
        print(f"❌ Error fetching emails: {e}")
        return []

def extract_email_body(payload):
    """Extract email body from Gmail API payload"""
    try:
        # Handle multipart messages
        if 'parts' in payload:
            for part in payload['parts']:
                if part.get('mimeType') == 'text/plain':
                    data = part.get('body', {}).get('data', '')
                    if data:
                        return base64.urlsafe_b64decode(data).decode('utf-8')
        
        # Handle single part messages
        elif payload.get('mimeType') == 'text/plain':
            data = payload.get('body', {}).get('data', '')
            if data:
                return base64.urlsafe_b64decode(data).decode('utf-8')
        
        return "No readable content"
        
    except Exception as e:
        print(f"❌ Error extracting email body: {e}")
        return "Error reading email content"

def auto_forward_loop(user_id, access_token, user_email):
    """Auto-forwarding loop for a specific user"""
    classifier = EmailClassifier()
    auto_forwarding_status[user_id] = True
    
    print(f"🚀 Auto-forwarding started for {user_email}")
    
    while auto_forwarding_status.get(user_id, False):
        try:
            print(f"🔄 Checking emails for {user_email}")
            
            # Fetch new emails
            new_emails = fetch_new_emails(access_token)
            
            if new_emails:
                print(f"📧 Found {len(new_emails)} new emails")
                
                for email in new_emails:
                    try:
                        # Classify email
                        category = classifier.classify_email(
                            email['subject'], 
                            email['body'], 
                            email['sender']
                        )
                        
                        print(f"🤖 Classified '{email['subject']}' as: {category}")
                        
                        # Forward email
                        success = forward_classified_email(
                            subject=email['subject'],
                            body=email['body'],
                            sender=email['sender'],
                            category=category,
                            access_token=access_token,
                            user_email=user_email
                        )
                        
                        log_email_to_supabase(
            user_email=user_email,
            subject=email['subject'],
            sender=email['sender'],
            body=email['body'],
            received_at=datetime.now().isoformat(),
            to=get_destination_for_category(category)
            
        )
                    
        
                        
                        if success:
                            destination = get_destination_for_category(category)
                            print(f"✅ Forwarded to {category}: {destination}")
                        else:
                            print(f"❌ Failed to forward email: {email['subject']}")
                            
                    except Exception as e:
                        print(f"❌ Error processing email '{email['subject']}': {e}")
            else:
                print(f"📭 No new emails for {user_email}")
            
            # Wait 5 minutes before next check
            for _ in range(120):  # 120 seconds = 2 minutes
                if not auto_forwarding_status.get(user_id, False):
                    break
                time.sleep(1)
                
        except Exception as e:
            print(f"❌ Error in auto-forwarding loop for {user_email}: {e}")
            time.sleep(60)  # Wait 1 minute on error
    
    print(f"🛑 Auto-forwarding stopped for {user_email}")

# ==================== BASIC ENDPOINTS ====================

@app.get("/")
async def root():
    return {
        "message": "AI-Based Email Management System",
        "authentication": "OAuth 2.0",
        "email_api": "Gmail API",
        "features": ["auto_forwarding", "ai_classification", "oauth_login"]
    }

@app.get("/health")
async def health_check():
    try:
        classifier = EmailClassifier()
        classifier_status = "running"
    except:
        classifier_status = "offline"
    
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "authentication": "running",
            "ai_classifier": classifier_status,
            "gmail_api": "ready"
        },
        "active_auto_forwarding": len([k for k, v in auto_forwarding_status.items() if v])
    }

# ==================== AUTHENTICATION ENDPOINTS ====================

@app.get("/auth/login")
async def login(request: Request):
    """Initiate Google OAuth login with Gmail API permissions"""
    redirect_uri = request.url_for('auth_callback')
    return await oauth.google.authorize_redirect(request, redirect_uri)

@app.get("/auth/callback")
async def auth_callback(request: Request, db: Session = Depends(get_db)):
    """Handle Google OAuth callback and store access token"""
    try:
        token = await oauth.google.authorize_access_token(request)
        user_info = token.get('userinfo')
        
        if not user_info:
            resp = await oauth.google.get('userinfo', token=token)
            user_info = resp.json()

        if not user_info:
            raise HTTPException(status_code=400, detail="Failed to get user info")

        # Check if user exists in database
        existing_user = db.query(User).filter(User.email == user_info['email']).first()

        if not existing_user:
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
            user_data = existing_user
            is_new_user = False

        # Store user and access token in session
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
            "message": "Successfully authenticated with Gmail API access",
            "user": {
                "id": user_data.id,
                "email": user_data.email,
                "name": user_data.name
            },
            "is_new_user": is_new_user,
            "permissions": ["gmail.readonly", "gmail.send"]
        })

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")

@app.post("/auth/logout")
async def logout(request: Request):
    """Logout user and stop auto-forwarding"""
    user = request.session.get('user')
    if user:
        user_id = user['id']
        # Stop auto-forwarding for this user
        auto_forwarding_status[user_id] = False
    
    request.session.pop('user', None)
    return JSONResponse({"success": True, "message": "Successfully logged out"})

@app.get("/auth/me")
async def get_current_user_info(request: Request):
    """Get current authenticated user info"""
    user = get_current_user(request)
    return JSONResponse({
        "user": {
            "id": user['id'],
            "email": user['email'],
            "name": user['name'],
            "has_gmail_access": bool(user.get('access_token'))
        }
    })

# ==================== EMAIL STATUS ====================

@app.get("/email/status")
async def email_status(request: Request):
    """Check if user has valid Gmail API access"""
    user = request.session.get('user')
    if user and user.get('access_token'):
        return {
            "has_credentials": True,
            "email_address": user.get('email'),
            "authentication_method": "OAuth 2.0",
            "api": "Gmail API"
        }
    else:
        return {
            "has_credentials": False,
            "email_address": None,
            "message": "Please log in to grant Gmail API access"
        }

# ==================== AUTO-FORWARDING ENDPOINTS ====================

@app.post("/email/start-auto-forward")
async def start_auto_forwarding(request: Request):
    """Start automatic email forwarding for authenticated user"""
    user = get_current_user(request)
    user_id = user['id']
    access_token = user.get('access_token')
    
    if not access_token:
        raise HTTPException(status_code=400, detail="No Gmail API access token available")
    
    if auto_forwarding_status.get(user_id, False):
        return {"message": "Auto-forwarding already running for this user"}
    
    # Start background thread for this user
    thread = threading.Thread(
        target=auto_forward_loop, 
        args=(user_id, access_token, user['email']), 
        daemon=True
    )
    thread.start()
    auto_forwarding_threads[user_id] = thread
    
    return {
        "success": True,
        "message": f"Auto-forwarding started for {user['email']}",
        "check_interval": "2 minutes",
        "method": "Gmail API"
    }

@app.post("/email/stop-auto-forward")
async def stop_auto_forwarding(request: Request):
    """Stop automatic email forwarding"""
    user = get_current_user(request)
    user_id = user['id']
    
    auto_forwarding_status[user_id] = False
    
    return {
        "success": True,
        "message": f"Auto-forwarding stopped for {user['email']}"
    }

@app.get("/email/auto-forward-status")
async def get_auto_forward_status(request: Request):
    """Check if auto-forwarding is running for current user"""
    user = get_current_user(request)
    user_id = user['id']
    
    is_running = auto_forwarding_status.get(user_id, False)
    
    return {
        "user_email": user['email'],
        "auto_forwarding_active": is_running,
        "processed_emails": len(processed_email_ids),
        "method": "Gmail API"
    }


@app.post("/test/classify")
async def test_classify_email(sample: EmailSample):
    """Test email classification"""
    try:
        classifier = EmailClassifier()
        category = classifier.classify_email(sample.subject, sample.body, sample.sender)
        destination = get_destination_for_category(category)
        
        return {
            "success": True,
            "classification": category,
            "destination": destination,
            "subject": sample.subject,
            "sender": sample.sender
        }
    except Exception as e:
        return JSONResponse({
            "success": False,
            "error": str(e)
        }, status_code=500)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
