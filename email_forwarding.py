from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr
import base64
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv
from typing import Optional
import uvicorn

load_dotenv()
app = FastAPI()

# Destination mapping for different categories
DESTINATION_MAP = {
    "support": "support@yourcompany.com",
    "sales": "salehmuhtadsm@gmail.com",
    "hr": "hr@yourcompany.com",
    "finance": "salehmuhtadsm97@gmail.com",
    "marketing": "marketing@yourcompany.com",
    "legal": "legal@yourcompany.com",
    "urgent": "urgent@yourcompany.com",
    "general": "general@yourcompany.com",
}

class EmailInfo(BaseModel):
    from_address: str
    subject: str
    body: str

class ForwardRequest(BaseModel):
    subject: str
    body: str
    sender: str
    destination: EmailStr
    access_token: str

def get_destination_for_category(category: str) -> str:
    """Get destination email based on category"""
    default_destination = os.getenv("FORWARD_TO", "admin@yourcompany.com")
    return DESTINATION_MAP.get(category.lower(), default_destination)

def forward_email_via_gmail_api(subject: str, body: str, sender: str, destination: str, access_token: str, user_email: str = None) -> bool:
   
    try:
        # Create the forwarded email content
        forward_body = f"""
---- Auto-Forwarded Email ----
Original From: {sender}
Original Subject: {subject}

{body}

---
This email was automatically forwarded by the AI Email Management System.
Forwarded by: {user_email or 'System'}
        """
        
        # Create the email message
        message = MIMEText(forward_body, 'plain', 'utf-8')
        message['To'] = destination
        message['Subject'] = f"[Auto-Forward] {subject}"
        
        # Note: Gmail API will automatically set the 'From' field to the authenticated user
        
        # Encode message as base64url (Gmail API requirement)
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        # Prepare Gmail API request
        url = 'https://gmail.googleapis.com/gmail/v1/users/me/messages/send'
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        data = {
            'raw': raw_message
        }
        
        # Send the email via Gmail API
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code in (200, 202):
            print(f"✅ Email forwarded successfully to {destination} via Gmail API")
            return True
        else:
            print(f"❌ Failed to forward email via Gmail API: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error forwarding email via Gmail API: {str(e)}")
        return False

def forward_classified_email(subject: str, body: str, sender: str, category: str, access_token: str, user_email: str = None) -> bool:
    """
    Forward email based on AI classification category using Gmail API
    
    Args:
        subject: Email subject
        body: Email body content
        sender: Original sender's email address
        category: AI classification category
        access_token: User's OAuth access token
        user_email: User's email address (for logging)
    
    Returns:
        bool: True if successful, False otherwise
    """
    destination = get_destination_for_category(category)
    
    # Enhanced subject line with category
    enhanced_subject = f"[{category.upper()}] {subject}"
    
    forward_body = f"""
---- AI-Classified Auto-Forward ----
Category: {category.upper()}
Original From: {sender}
Original Subject: {subject}

{body}

---
This email was automatically classified and forwarded by the AI Email Management System.
Classification: {category}
Forwarded by: {user_email or 'System'}
    """
    
    try:
        # Create the email message
        message = MIMEText(forward_body, 'plain', 'utf-8')
        message['To'] = destination
        message['Subject'] = enhanced_subject
        
        # Encode message as base64url
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        # Prepare Gmail API request
        url = 'https://gmail.googleapis.com/gmail/v1/users/me/messages/send'
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        data = {
            'raw': raw_message
        }
        
        # Send the email via Gmail API
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code in (200, 202):
            print(f"✅ Classified email forwarded to {category}: {destination}")
            return True
        else:
            print(f"❌ Failed to forward classified email: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error forwarding classified email: {str(e)}")
        return False

# API Endpoints
@app.get("/")
async def root():
    return {"message": "Email Forwarder API - Gmail API Integration"}

@app.post("/forward-email")
async def forward_email_endpoint(request: ForwardRequest):
    """
    Manually forward an email using Gmail API
    """
    try:
        success = forward_email_via_gmail_api(
            subject=request.subject,
            body=request.body,
            sender=request.sender,
            destination=request.destination,
            access_token=request.access_token
        )
        
        if success:
            return {"success": True, "message": f"Email forwarded to {request.destination}"}
        else:
            raise HTTPException(status_code=500, detail="Failed to forward email")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/forward-classified")
async def forward_classified_endpoint(
    subject: str,
    body: str,
    sender: str,
    category: str,
    access_token: str,
    user_email: str = None
):
    """
    Forward email based on classification category using Gmail API
    """
    try:
        success = forward_classified_email(subject, body, sender, category, access_token, user_email)
        
        if success:
            destination = get_destination_for_category(category)
            return {
                "success": True, 
                "message": f"Email classified as '{category}' and forwarded to {destination}",
                "category": category,
                "destination": destination
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to forward classified email")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/categories")
async def get_categories():
    """
    Get available forwarding categories and their destinations
    """
    return {
        "categories": DESTINATION_MAP,
        "default": os.getenv("FORWARD_TO", "admin@yourcompany.com")
    }

@app.get("/health")
async def health_check():
   
    return {
        "status": "healthy",
        "service": "Gmail API Email Forwarding",
        "authentication": "OAuth 2.0"
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)