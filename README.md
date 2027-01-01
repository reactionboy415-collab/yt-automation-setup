# Free 24/7 YouTube Shorts Auto-Uploader

Automate your YouTube Shorts channel for free with a **one-time setup**. This web app pulls ready-made videos from a public GitHub folder, uses **Gemini AI** to generate a catchy title (under 90 chars), description, and tags (under 480 chars), and uploads **2 Shorts every day** (10:00 AM & 7:00 PM IST) with the AI disclosure (`containsSyntheticMedia: True`) enabled.

> **No coding or local setup required.** Deploy directly from this repository on Render—just plug in your own environment variables.

---

## What This App Does
- Fetches a random `.mp4` Short from the GitHub video source (without hitting GitHub API rate limits)
- Generates SEO-friendly **Title (<90 chars)**, **Description**, and **Tags (<480 chars)** using **Gemini 3.5 Flash Lite**
- Uploads **2 Shorts daily** automatically at **10:00 AM & 7:00 PM IST**
- Marks uploaded videos with **AI / Synthetic Content = Yes**
- Built-in web dashboard (`/`), one-time OAuth login helper (`/login`), and health endpoint (`/health`)

---

## Step-by-Step Setup Guide

### Step 1: Get Your Gemini API Key (Google AI Studio)
1. Open [Google AI Studio](https://aistudio.google.com/).
2. Sign in with your Google account.
3. Click **Get API key** → **Create API key**.
4. Copy and save this key—you will add it as `GEMINI_API_KEY` on Render.

---

### Step 2: Create YouTube OAuth Credentials (Google Cloud Console)
1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a **New Project** (e.g., `yt-autopilot`).
3. Go to **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
4. Go to **APIs & Services → OAuth consent screen**:
   - Choose **External** → Click **Create**.
   - Fill in the **App name**, **User support email**, and **Developer contact email**.
   - Click **Save and Continue** through Scopes and Test Users.
   - Under **Test users**, add the Gmail address of the YouTube channel you want to automate.
   - *(Recommended)* Go back to the OAuth consent screen dashboard and click **Publish App** so your login token does not expire every 7 days.
5. Go to **APIs & Services → Credentials**:
   - Click **+ Create Credentials → OAuth client ID**.
   - Set **Application type** to **Desktop app** (this allows `http://localhost` redirect).
   - Click **Create**, then click **Download JSON**.
6. Open the downloaded `.json` file in Notepad/any text editor and **copy the entire text**. You will paste this as `CLIENT_SECRETS_JSON` on Render.

> **Security Tip:** Keep your `client_secrets.json` out of any public GitHub repo. Store it only inside Render's Environment Variables.

---

### Step 3: Deploy Directly on Render (Using This Repo)
You don't need to fork or upload code manually—deploy straight from this repository:

1. Create a free account or log in at [Render](https://render.com/).
2. Click **New + → Web Service**.
3. Choose **Public Git Repository** and paste this exact URL:
   ```text
   https://github.com/reactionboy415-collab/yt-automation-setup
   ```
4. Configure the service settings:
   - **Runtime:** `Python 3`
   - **Build Command:**
     ```bash
     pip install -r requirements.txt
     ```
   - **Start Command:**
     ```bash
     gunicorn app:app --workers 1 --threads 2 --timeout 120
     ```
     *(Keep `--workers 1` so the daily scheduler does not run duplicate uploads.)*
   - **Instance Type:** `Free`
5. Scroll down to **Environment Variables** and add these two first:
   | Key | Value |
   | :--- | :--- |
   | `GEMINI_API_KEY` | Your Google AI Studio API key from Step 1 |
   | `CLIENT_SECRETS_JSON` | Entire JSON text copied from your downloaded Google Cloud file in Step 2 |
6. Click **Create Web Service** and wait ~2 minutes for the first deploy to go **Live**.

---

### Step 4: Connect Your YouTube Channel (One-Time Login)
1. Once deployed, open your Render URL (e.g., `[https://your-app.onrender.com](https://your-app.onrender.com)`).
2. Click **Connect / Re-login YouTube** (or go to `/login`).
3. Click the Google Login link and select your YouTube channel account.
   - If you see *"Google hasn't verified this app"*, click **Advanced → Go to [your app] (unsafe) → Continue**.
4. After approving, your browser will redirect to `http://localhost/?code=...` and show *"This site can't be reached"* — **this is normal**.
5. **Copy the full URL** from your browser's address bar.
6. Go back to your Render `/login` page, paste the URL into the box, and click **Generate Token**.
7. **Important (Make Login Permanent):** Copy the entire JSON output displayed on the screen.
8. Go back to **Render Dashboard → Your Service → Environment → Add Environment Variable**:
   | Key | Value |
   | :--- | :--- |
   | `YT_TOKEN_JSON` | Entire JSON token copied from `/login` |
9. Save changes so Render redeploys with your saved token. Now your login persists even if the server restarts.

---

### Step 5: Test Your Automation
Open your Render dashboard (`/`) and click **Test Upload Now** (or visit `/run-now`).
Within ~30–60 seconds, a random Short with an AI-generated title, description, and tags will be uploaded to your YouTube channel.

---

### Step 6: Keep It Running 24/7 (Free)
Render's free tier typically sleeps after 15 minutes of inactivity. To keep your scheduler awake 24/7:
1. Create a free account at [UptimeRobot](https://uptimerobot.com/).
2. Click **+ Add New Monitor**.
3. Set:
   - **Monitor Type:** `HTTP(s)`
   - **URL:** `https://your-app-name.onrender.com/health`
   - **Monitoring Interval:** `5 minutes`
4. Click **Create Monitor**.

Your YouTube Shorts channel is now on 24/7 autopilot!

---

## Credits & Links
Built by **Chirag Rathi** ([Build With Chirag](https://youtube.com/@buildwithchirag9))

- **Portfolio & Blog:** [chiragrathi.is-a.dev](https://chiragrathi.is-a.dev/)
- **GitHub Profile:** [github.com/reactionboy415-collab](https://github.com/reactionboy415-collab)
- **This Repository:** [github.com/reactionboy415-collab/yt-automation-setup](https://github.com/reactionboy415-collab/yt-automation-setup)
