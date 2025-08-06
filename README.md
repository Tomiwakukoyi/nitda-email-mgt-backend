# Integrated Email Forwarding & Authentication System

This system combines Google OAuth authentication with AI-powered email forwarding. Users can sign in with their Google account and set up their email credentials for automatic email classification and forwarding.

## Features

- **Google OAuth Authentication**: Secure login using Google accounts
- **Email Credentials Management**: Users can securely store their email credentials
- **AI Email Classification**: Uses Ollama to classify emails into categories
- **Automatic Email Forwarding**: Forwards emails based on AI classification
- **Multi-user Support**: Each user has their own email credentials and forwarding rules

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Environment Configuration

Copy `env.example` to `.env` and configure:

```bash
cp env.example .env
```

Edit `.env` with your Google OAuth credentials:
- Get Google OAuth credentials from [Google Cloud Console](https://console.cloud.google.com/)
- Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`
- Set a secure `SECRET_KEY`

### 3. Start Ollama (for AI classification)

```bash
# Install Ollama if not already installed
curl -fsSL https://ollama.ai/install.sh | sh

# Pull the model
ollama pull phi3
```

### 4. Run the Application

```bash
python main.py
```

The server will start on `http://localhost:8000`

## API Endpoints

### Authentication
- `GET /auth/login` - Initiate Google OAuth login
- `GET /auth/callback` - Handle OAuth callback
- `POST /auth/logout` - Logout user
- `GET /auth/me` - Get current user info

### Email Setup
- `POST /email/setup` - Set up email credentials
- `GET /email/status` - Check email setup status

### Email Forwarding
- `GET /email/latest` - Get latest email
- `POST /email/start-auto-forward` - Start automatic forwarding
- `POST /email/stop-auto-forward` - Stop automatic forwarding
- `GET /email/auto-forward-status` - Check forwarding status

## Usage Flow

1. **User Authentication**:
   - User visits `/auth/login`
   - Completes Google OAuth
   - Gets authenticated session

2. **Email Setup**:
   - User calls `POST /email/setup` with their email credentials
   - System stores credentials securely for that user

3. **Start Auto-Forwarding**:
   - User calls `POST /email/start-auto-forward`
   - System begins checking emails every 2 minutes
   - AI classifies each email and forwards accordingly

## Security Features

- **Session-based Authentication**: Secure user sessions
- **User-specific Credentials**: Each user's email credentials are isolated
- **OAuth Integration**: No password storage, uses Google's secure authentication
- **Automatic Cleanup**: Credentials are removed on logout

## File Structure

- `main.py` - Integrated FastAPI application
- `models.py` - Database models and setup
- `aiCLassifier.py` - AI email classification using Ollama
- `authentication.py` - Original authentication module
- `email_forwarding.py` - Original email forwarding module

## Notes

- The system uses SQLite by default (configurable via `DATABASE_URL`)
- Email credentials are stored in memory (not persistent across restarts)
- AI classification requires Ollama to be running locally
- Gmail requires "Less secure app access" or App Passwords for IMAP/SMTP 