import requests

class EmailClassifier:
    def __init__(self, model="phi3"):
        self.ollama_url = "http://localhost:11434/api/generate"
        self.model = model
        self.categories = ["support", "sales", "hr", "finance", "marketing", "legal", "urgent", "general", "other"]

    def test_connection(self):
        """Test Ollama connection"""
        try:
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def classify_email(self, subject, body, sender=""):
        """Classify email using Ollama"""
        prompt = f"""Classify this email into ONE category: {', '.join(self.categories)}

From: {sender}
Subject: {subject}
Body: {body[:500]}...

Respond with only the category name (lowercase):"""

        try:
            response = requests.post(self.ollama_url, json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1}
            }, timeout=20)

            if response.status_code == 200:
                category = response.json().get('response', '').strip().lower()
                return category if category in self.categories else "other"
            return "other"
        except:
            return "other"

    def get_all_categories(self):
        """Get available categories"""
        return self.categories

# Simple function for easy use
def classify_email_with_ollama(subject, body, sender=""):
    classifier = EmailClassifier()
    return classifier.classify_email(subject, body, sender)

def test_ollama_connection():
    classifier = EmailClassifier()
    return classifier.test_connection()