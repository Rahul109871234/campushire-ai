# CampusHire AI Auto-Tracker Browser Extension (Chrome / Edge MV3)

Automatically logs submitted job applications from **LinkedIn**, **Workday**, **Greenhouse**, **Lever**, **Ashby**, **Instahyre**, **Internshala**, **Unstop**, and **Naukri** straight into your local CampusHire AI Application Tracker—with today's date, platform badge, process stage, and a 5-day follow-up reminder.

## How It Works
- Passively listens for application confirmation banners/URLs (e.g. `"Your application was sent"`, `"Thank you for applying"`, `/confirmation`) **when you submit an application**.
- Never auto-applies, never bypasses logins/CAPTCHAs, and never scrapes private feeds.
- Posts `{ company_name, role_title, source_platform, application_url, status: "Applied" }` directly to `http://127.0.0.1:8000/api/v1/applications`.

## 3-Step Installation
1. Open `chrome://extensions` (or `edge://extensions`).
2. Turn ON **Developer mode** (top right).
3. Click **Load unpacked** and select `campushire-ai/browser-extension`.
