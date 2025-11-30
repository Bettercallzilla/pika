from flask import Flask, request, jsonify
from playwright.sync_api import sync_playwright
import requests
import time
import random
import re
import html
from urllib.parse import quote
import threading
import os

app = Flask(__name__)

# Configuration
TEMPMail_API_TOKEN = os.getenv("TEMPMail_API_TOKEN", "81|GuaySUpBVlxxVCTUSVsv0yP0c5Ki9xo2mzNvAAJu1d32858b")
PASSWORD = os.getenv("PASSWORD", "Mayday2023@@@")
REQUIRED_API_KEY = "bettercallghaith"

FIRST_NAMES = ["James", "Olivia", "Sophia", "Lucas", "Emma", "Noah", "Ava", "Liam", "Isabella", "Mia"]
LAST_NAMES = ["Smith", "Johnson", "Brown", "Davis", "Wilson", "Moore", "Taylor", "Anderson", "Thomas", "Jackson"]

def create_email():
    r = requests.post("https://api.tempmail.co/v1/addresses", 
                      headers={"Authorization": f"Bearer {TEMPMail_API_TOKEN}"})
    if r.status_code != 201:
        raise Exception(f"Failed to create email: {r.status_code}")
    
    email = r.json().get("email") or r.json().get("data", {}).get("email")
    if not email:
        raise Exception("Failed to extract email from response")
    return email

def get_magic_link(email):
    headers = {"Authorization": f"Bearer {TEMPMail_API_TOKEN}"}
    for i in range(60):
        try:
            inbox = requests.get(f"https://api.tempmail.co/v1/addresses/{quote(email)}/emails", 
                                headers=headers).json()
            
            for msg in inbox.get("data", []):
                if "pika" in msg.get("from", "").lower():
                    uuid = msg["uuid"]
                    body_response = requests.get(f"https://api.tempmail.co/v1/emails/{uuid}", 
                                                headers=headers)
                    body = body_response.json()["data"]["body"]
                    
                    match = re.search(r'https://login\.pika\.art/auth/v1/verify\?[^"\')\s<]+', body)
                    if match:
                        raw_link = match.group(0)
                        decoded_link = html.unescape(raw_link)
                        return decoded_link
        except:
            pass
        time.sleep(2)
    raise Exception("No verification link received within 120 seconds")

def create_verified_account():
    email = create_email()
    name = random.choice(FIRST_NAMES) + " " + random.choice(LAST_NAMES)

    with sync_playwright() as p:
        browser = p.firefox.launch(headless=True)
        context = browser.new_context(viewport={"width": 1200, "height": 800})
        page = context.new_page()

        try:
            page.goto("https://pika.art/signup", wait_until="networkidle")
            page.fill('input[type="email"]', email)
            page.fill('input[type="password"]', PASSWORD)
            
            if page.locator('input[placeholder*="name"]').count() > 0:
                page.fill('input[placeholder*="name"]', name)
            
            page.click('button:has-text("Sign up")')
            page.wait_for_load_state("networkidle", timeout=15000)

            verification_link = get_magic_link(email)
            page.goto(verification_link, wait_until="networkidle", timeout=30000)
            page.wait_for_load_state("networkidle", timeout=10000)

            return {
                "email": email,
                "password": PASSWORD,
                "name": name,
                "status": "verified"
            }
            
        finally:
            browser.close()

@app.route('/create-account', methods=['POST'])
def create_account_endpoint():
    # Verify API key
    api_key = request.headers.get('Authorization', '').replace('Bearer ', '')
    
    if api_key != REQUIRED_API_KEY:
        return jsonify({"error": "Invalid API key"}), 401

    try:
        account = create_verified_account()
        return jsonify({
            "success": True,
            "account": account
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/', methods=['GET'])
def health_check():
    return jsonify({"status": "ready", "endpoint": "/create-account"})

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
