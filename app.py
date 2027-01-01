import json
import os
import random
import re
import tempfile
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import pytz
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, jsonify, render_template_string, request
from google import genai
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

app = Flask(__name__)

# ---------------- CONFIG ----------------
GITHUB_FOLDER_URL = "https://github.com/reactionboy415-collab/yt-automation/tree/main/roblox-vidoes"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com/reactionboy415-collab/yt-automation/main/roblox-vidoes"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
REDIRECT_URI = "http://localhost"  # User pastes this final redirect URL back into the web UI
IST = pytz.timezone("Asia/Kolkata")

# In-memory uploaded log (resets only on redeploy; enough for simple free setup)
UPLOADED_FILES = set()
LAST_LOG = "Waiting for next scheduled run..."
TOKEN_CACHE_PATH = "token_cache.json"

# ---------------- HELPERS ----------------
def get_client_config():
    raw = os.environ.get("CLIENT_SECRETS_JSON", "").strip()
    if not raw:
        raise ValueError("CLIENT_SECRETS_JSON environment variable is missing.")
    return json.loads(raw)


def load_credentials():
    # Priority 1: Env variable (survives Render restarts/redeploys)
    raw_token = os.environ.get("YT_TOKEN_JSON", "").strip()
    if raw_token:
        creds = Credentials.from_authorized_user_info(json.loads(raw_token), SCOPES)
    elif os.path.exists(TOKEN_CACHE_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_CACHE_PATH, SCOPES)
    else:
        return None

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(TOKEN_CACHE_PATH, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
    return creds


def clean_title_from_filename(filename: str) -> str:
    name = re.sub(r"\.mp4$", "", filename, flags=re.IGNORECASE)
    name = re.sub(r"_\d+$", "", name)
    name = name.replace("_", " ").replace("-", " ").strip()
    return name


def generate_seo_with_gemini(raw_title: str) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is missing.")

    client = genai.Client(api_key=api_key)
    prompt = f"""
You are a YouTube Shorts SEO expert.
Given this raw video title: "{raw_title}"

Return ONLY a valid JSON object (no markdown, no code fences) with these exact keys:
- "title": catchy YouTube Shorts title strictly under 90 characters (include #shorts)
- "description": engaging 2-3 line description with relevant hashtags
- "tags": array of short keywords whose combined comma-separated length is strictly under 480 characters
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    text = response.text.strip()
    text = re.sub(r"^```json\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    data = json.loads(text)

    title = str(data.get("title", raw_title)).strip()[:89]
    description = str(data.get("description", f"{raw_title} #shorts")).strip()
    raw_tags = data.get("tags", ["shorts", "roblox", "story"])

    # Ensure total tag character length stays strictly under 480 chars
    tags = []
    total_len = 0
    for t in raw_tags:
        t = str(t).strip()
        if not t:
            continue
        add_len = len(t) + (1 if tags else 0)
        if total_len + add_len <= 475:
            tags.append(t)
            total_len += add_len

    return {"title": title, "description": description, "tags": tags}


def fetch_random_video_from_github():
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(GITHUB_FOLDER_URL, headers=headers, timeout=20)
    resp.raise_for_status()

    # Extract all .mp4 filenames directly from the public GitHub folder page (avoids API rate limits)
    matches = re.findall(r'roblox-vidoes/([^/"\'?]+\.mp4)', resp.text)
    mp4_names = sorted(set(matches))

    if not mp4_names:
        raise ValueError("No MP4 videos found in the GitHub folder.")

    available = [name for name in mp4_names if name not in UPLOADED_FILES]
    if not available:
        UPLOADED_FILES.clear()
        available = mp4_names

    chosen_name = random.choice(available)
    download_url = f"{GITHUB_RAW_BASE}/{chosen_name}"
    return chosen_name, download_url


def upload_short_job():
    global LAST_LOG
    try:
        creds = load_credentials()
        if not creds or not creds.valid:
            LAST_LOG = f"[{datetime.now(IST).strftime('%d %b %I:%M %p')}] Not logged in. Open /login first."
            return LAST_LOG

        filename, download_url = fetch_random_video_from_github()
        raw_title = clean_title_from_filename(filename)
        seo = generate_seo_with_gemini(raw_title)

        # Download MP4 to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            with requests.get(download_url, stream=True, timeout=60) as r:
                r.raise_for_status()
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        tmp.write(chunk)
            tmp_path = tmp.name

        try:
            youtube = build("youtube", "v3", credentials=creds)
            body = {
                "snippet": {
                    "title": seo["title"],
                    "description": seo["description"],
                    "tags": seo["tags"],
                    "categoryId": "24",  # Entertainment
                },
                "status": {
                    "privacyStatus": "public",
                    "selfDeclaredMadeForKids": False,
                    "containsSyntheticMedia": True,  # AI Use = YES
                },
            }
            media = MediaFileUpload(tmp_path, mimetype="video/mp4", resumable=True)
            req = youtube.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media,
            )
            res = req.execute()
            video_id = res.get("id")
            UPLOADED_FILES.add(filename)
            LAST_LOG = (
                f"[{datetime.now(IST).strftime('%d %b %I:%M %p')}] "
                f"Uploaded: {seo['title']} (ID: {video_id}) from {filename}"
            )
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        return LAST_LOG
    except Exception as e:
        LAST_LOG = f"[{datetime.now(IST).strftime('%d %b %I:%M %p')}] ERROR: {e}"
        return LAST_LOG


# ---------------- SCHEDULER (2 SHORTS/DAY IST) ----------------
scheduler = BackgroundScheduler(timezone=IST)
scheduler.add_job(upload_short_job, "cron", hour=10, minute=0)  # 10:00 AM IST
scheduler.add_job(upload_short_job, "cron", hour=19, minute=0)  # 07:00 PM IST
scheduler.start()


# ---------------- ROUTES ----------------
@app.route("/")
def home():
    creds = None
    logged_in = False
    try:
        creds = load_credentials()
        logged_in = bool(creds and creds.valid)
    except Exception:
        pass

    html = """
    <!DOCTYPE html>
    <html>
    <head>
      <title>YouTube Shorts Auto-Uploader</title>
      <style>
        body { font-family: Arial, sans-serif; max-width: 720px; margin: 40px auto; padding: 20px; background: #0f172a; color: #f8fafc; }
        .card { background: #1e293b; padding: 20px; border-radius: 12px; margin-bottom: 16px; }
        a.btn { display: inline-block; padding: 10px 18px; background: #22c55e; color: #052e16; text-decoration: none; border-radius: 8px; font-weight: bold; }
        code { background: #0f172a; padding: 2px 6px; border-radius: 4px; }
      </style>
    </head>
    <body>
      <h2>YouTube Shorts Auto-Pilot (24/7)</h2>
      <div class="card">
        <p><b>Status:</b> {{ "Connected & Running" if logged_in else "Not Connected" }}</p>
        <p><b>Schedule:</b> Daily 10:00 AM & 07:00 PM IST (2 Shorts/day)</p>
        <p><b>Last Activity:</b> {{ last_log }}</p>
        <a class="btn" href="/login">Connect / Re-login YouTube</a>
        <a class="btn" style="background:#38bdf8; margin-left:8px;" href="/run-now">Test Upload Now</a>
      </div>
      <div class="card">
        <p>Tip: Add this URL + <code>/health</code> to UptimeRobot (every 5 min) so Render free tier stays awake.</p>
      </div>
    </body>
    </html>
    """
    return render_template_string(html, logged_in=logged_in, last_log=LAST_LOG)


@app.route("/health")
def health():
    return jsonify({"status": "ok", "last_log": LAST_LOG}), 200


@app.route("/run-now")
def run_now():
    result = upload_short_job()
    return jsonify({"result": result})


@app.route("/login", methods=["GET", "POST"])
def login():
    try:
        client_config = get_client_config()
    except Exception as e:
        return f"<h3>Error: {e}</h3><p>Add CLIENT_SECRETS_JSON in Render Environment Variables first.</p>"

    if request.method == "GET":
        flow = Flow.from_client_config(client_config, scopes=SCOPES, redirect_uri=REDIRECT_URI)
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return render_template_string("""
        <!DOCTYPE html>
        <html>
        <head><title>YouTube OAuth Login</title></head>
        <body style="font-family:Arial; max-width:720px; margin:40px auto; padding:20px; background:#0f172a; color:#f8fafc;">
          <h2>Step 1: Open Google Login Link</h2>
          <p><a href="{{ auth_url }}" target="_blank" style="color:#38bdf8; font-weight:bold;">Click here to login with your YouTube account</a></p>
          <p>Login ke baad browser <code>http://localhost/?code=...</code> page par jayega (site can't be reached dikhega — normal hai).</p>
          <h2>Step 2: Paste that full URL below</h2>
          <form method="POST">
            <input type="text" name="redirect_url" placeholder="http://localhost/?code=..." required style="width:100%; padding:10px; border-radius:6px; border:none;">
            <br><br>
            <button type="submit" style="padding:10px 20px; background:#22c55e; border:none; border-radius:6px; font-weight:bold; cursor:pointer;">Generate Token</button>
          </form>
        </body>
        </html>
        """, auth_url=auth_url)

    # POST: Exchange pasted redirect URL for token
    pasted_url = request.form.get("redirect_url", "").strip()
    parsed = urlparse(pasted_url)
    code_list = parse_qs(parsed.query).get("code")
    if not code_list:
        return "<h3>Invalid URL</h3><p>URL ke andar <code>code=</code> nahi mila. Dobara paste karo.</p><a href='/login'>Back</a>"

    code = code_list[0]
    flow = Flow.from_client_config(client_config, scopes=SCOPES, redirect_uri=REDIRECT_URI)
    flow.fetch_token(code=code)
    creds = flow.credentials
    token_json = creds.to_json()

    with open(TOKEN_CACHE_PATH, "w", encoding="utf-8") as f:
        f.write(token_json)

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head><title>Login Success</title></head>
    <body style="font-family:Arial; max-width:760px; margin:40px auto; padding:20px; background:#0f172a; color:#f8fafc;">
      <h2 style="color:#22c55e;">YouTube Login Successful!</h2>
      <p><b>Important (1-Time Permanent Setup):</b> Neeche diya gaya poora JSON copy karke Render ke Environment Variables mein <code>YT_TOKEN_JSON</code> naam se save kar do. Iske baad server restart hone par bhi login nahi udega.</p>
      <textarea readonly style="width:100%; height:180px; background:#1e293b; color:#f8fafc; padding:10px; border-radius:8px;">{{ token_json }}</textarea>
      <br><br>
      <a href="/" style="color:#38bdf8;">Back to Dashboard</a>
    </body>
    </html>
    """, token_json=token_json)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
