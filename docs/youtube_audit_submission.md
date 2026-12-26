# YouTube API Services Audit & Google OAuth Verification Package

> **App Name:** Newspaper Exclusive Studio  
> **Support / Developer Email:** `princekumar992651@gmail.com`  
> **Live Domain URL:** `<REPLACE_WITH_LIVE_DOMAIN_URL>` *(e.g. `https://shorts-empire-studio.pages.dev`)*  
> **Privacy Policy URL:** `<REPLACE_WITH_LIVE_DOMAIN_URL>/privacy.html`  
> **Terms of Service URL:** `<REPLACE_WITH_LIVE_DOMAIN_URL>/terms.html`  
> **Google Cloud Project Number:** `<REPLACE_WITH_GCP_PROJECT_NUMBER>`  
> **Unlisted Demo Video URL:** `<REPLACE_WITH_DEMO_VIDEO_URL>`  
> **Audit Form:** https://support.google.com/youtube/contact/yt_api_form

---

## 1. Google Cloud Console — Scope-by-Scope Justification

All 3 scopes currently requested in `studio_web/functions/api/oauth/youtube.js` are **actively used** (`access_type=offline`, `prompt=consent`). None are unused or over-broad.

| Scope | Used In (Code Evidence) | Justification to Paste into GCP Console |
|---|---|---|
| `https://www.googleapis.com/auth/youtube.upload` | `studio_web/functions/api/publish.js` (`videos.insert` resumable upload), `scripts/social_sync.py` (`_upload_youtube_resumable`) | Used solely to upload and schedule short-form videos that the authorized channel owner has reviewed and explicitly approved in Newspaper Exclusive Studio. Includes video title, description, tags, category ID, privacy/schedule (`publishAt`), `selfDeclaredMadeForKids: false`, and synthetic-media disclosure (`containsSyntheticMedia`). |
| `https://www.googleapis.com/auth/youtube.readonly` | `studio_web/functions/api/oauth/youtube.js` & `channels.js` (`channels.list?mine=true`), `scripts/social_sync.py` (`videos.list?part=statistics`) | Used to identify the linked YouTube channel (channel ID, title, and custom handle) after OAuth consent so the operator can confirm the destination account, and to read basic video-level performance statistics (views, likes, and comment counts) for display inside the operator's private analytics dashboard. |
| `https://www.googleapis.com/auth/youtube.force-ssl` | `scripts/social_sync.py` (`commentThreads.list`, `comments.insert`) | Required by YouTube Data API v3 to read comment threads on the connected channel's own published videos and to submit creator-approved replies (neither `youtube.upload` nor `youtube.readonly` grants comment write/reply access). The app does not modify or delete third-party videos, playlists, or subscriptions. |

---

## 2. App Description & YouTube API Services Audit Form Answers

Use these crisp, factual answers when submitting https://support.google.com/youtube/contact/yt_api_form:

### Short App Description (OAuth Consent Screen & Audit Form)
> **Newspaper Exclusive Studio** is a private, internal creator editorial and scheduling workspace built to manage our own authorized YouTube channel(s). Operators review completed short-form news/explainer videos before publication (`approve_first` default), upload and schedule videos via YouTube Data API v3 with synthetic-media disclosure (`containsSyntheticMedia`), monitor basic video performance statistics (`views`, `likes`, `commentCount`), and moderate/reply to viewer comments on their own videos. All non-public endpoints are secured behind server-side session authentication, and no Google/YouTube user data is sold, rented, or shared with third parties for advertising.

### Compliance Answers (Ready to Paste)

- **Is this an internal/creator tool or public SaaS?**  
  Internal / single-operator creator editorial studio used strictly on YouTube channels that the operator owns and is explicitly authorized to manage. It is not a public multi-tenant growth tool or open SaaS marketplace.

- **How does content approval work before publishing?**  
  The default workflow is **`approve_first`** (human-in-the-loop review). Finished videos stay in `awaiting_approval` until the operator manually inspects the video, title, description, tags, compliance score, and source citations inside the studio dashboard (or via private Telegram approval card) and explicitly clicks **Approve & Publish** or **Schedule**.

- **Synthetic / Altered Media Disclosure:**  
  For videos containing AI-assisted narration/voiceover, the uploader explicitly sets YouTube Data API v3's `status.containsSyntheticMedia` flag to `true` (defaulting to `true` whenever `requires_synthetic_disclosure` is flagged by our compliance check), and `status.selfDeclaredMadeForKids` to `false`.

- **No Unauthorized Scraping, Re-uploading, or Spam:**  
  The studio does not scrape protected YouTube pages, does not re-upload third-party copyrighted videos, does not perform automated bulk/mass-account uploads, and does not post spam comments. Uploads respect an automated soft quota guard (`8,200 / 10,000` daily units), an operator-configured daily post cap, and comment replies are capped (`MAX_AUTO_REPLIES_PER_RUN = 5`) and staggered, skipping generic/spam comments and responding only to legitimate comments on the channel's own videos.

- **Data Storage, Retention & Revocation:**  
  OAuth tokens, channel metadata, video statistics, and cached comment entries are stored in a private Supabase PostgreSQL database with RLS enabled (accessed server-side only via service role behind authenticated Cloudflare Pages functions). Users can revoke access at any time at https://security.google.com/settings/security/permissions or request deletion via `princekumar992651@gmail.com`. Temporary MP4 staging objects are deleted automatically after upload.

- **Privacy Policy & Terms Compliance:**  
  Both `/privacy.html` and `/terms.html` are publicly accessible without login, linked visibly from the unauthenticated homepage `/`, reference the YouTube Terms of Service (https://www.youtube.com/t/terms), Google Privacy Policy (https://policies.google.com/privacy), and Google Security Settings revocation link (https://security.google.com/settings/security/permissions).

---

## 3. Step-by-Step Demo Video Shot List (90–150 seconds, Unlisted YouTube Video)

Record your screen in 1080p with **no secrets/passwords visible** (blur or use incognito/separate profile for passwords, keep URL bar visible!). Upload as **Unlisted** on YouTube.

1. **`0:00 – 0:15` — Public Homepage & Legal Pages (Logged Out):**
   - Open `<REPLACE_WITH_LIVE_DOMAIN_URL>/` in an incognito window.
   - Show the **Newspaper Exclusive Studio** description card and login form, then briefly click **Privacy Policy** (`/privacy.html`) and **Terms of Service** (`/terms.html`) to confirm both load publicly without login.
2. **`0:15 – 0:30` — Operator Login & Channels Tab:**
   - Sign in to the Control Room and open the **Channels** tab.
   - Point out the YouTube Daily API Quota meter (`0 / 10,000`, soft cap `8,200`) and click **Connect YouTube**.
3. **`0:30 – 0:55` — Google OAuth Consent Screen (CRITICAL):**
   - Select your Google account, pass the unverified-app warning if shown ("Advanced → Go to Newspaper Exclusive Studio"), and **PAUSE 2–3 FULL SECONDS** on the OAuth consent/permission screen!
   - **MUST be clearly readable:** the browser address bar showing `client_id=...` and the 3 requested scopes (upload videos, view YouTube account/stats, manage/reply to comments).
   - Click **Continue / Allow** and show the redirect back to **Channels** with the connected channel name/handle (`youtube.readonly` proof).
4. **`0:55 – 1:25` — Human Review & Video Upload / Scheduling (`youtube.upload`):**
   - Open **Vault & Policy** tab, show a video in **Awaiting Approval**, expand its SEO metadata and compliance check (note `approve_first` + `containsSyntheticMedia`).
   - Trigger an upload (or show a freshly uploaded test Short in **Published** and open its YouTube Studio entry showing the uploaded video + altered/synthetic content setting).
5. **`1:25 – 1:45` — Video Statistics Sync (`youtube.readonly`):**
   - Open the **Analytics** tab, click **Sync Now**, and show real `views`, `likes`, and `comments` synced for the connected channel's videos.
6. **`1:45 – 2:10` — Comments Inbox & Reply (`youtube.force-ssl`):**
   - Open the **Comments** tab, show a real comment fetched from the connected channel's video, approve/submit one genuine reply, and briefly refresh the YouTube video comment thread to show the reply live.
7. **`2:10 – 2:20` — Revocation Notice:**
   - Open https://security.google.com/settings/security/permissions (or mention it clearly in voiceover/on-screen caption) showing where a user can revoke access anytime, and note `princekumar992651@gmail.com`.

---

## 4. Final Pre-Submission Checklist

- [x] App Name standardized: **Newspaper Exclusive Studio**
- [x] Support Email: **`princekumar992651@gmail.com`**
- [x] Public homepage `/` explains the app and links to `/privacy.html` and `/terms.html` without requiring login
- [x] Public `/privacy.html` and `/terms.html` created with YouTube ToS, Google Privacy Policy, and Google Security Settings links
- [x] `_middleware.js` explicitly allowlists `GET`/`HEAD` for `/`, `/index.html`, `/privacy`, `/privacy.html`, `/terms`, `/terms.html`, and `/google*.html`
- [x] OAuth scopes audited (`youtube.upload`, `youtube.readonly`, `youtube.force-ssl` — all 3 actively used; `access_type=offline`, `prompt=consent`)
- [ ] **Live Domain URL:** `<REPLACE_WITH_LIVE_DOMAIN_URL>` *(verify homepage, `/privacy.html`, `/terms.html` return HTTP 200 after Cloudflare deploys)*
- [ ] **Google Search Console domain ownership verified** for `<REPLACE_WITH_LIVE_DOMAIN_URL>` (upload `google*.html` to `studio_web/` if using HTML file verification)
- [ ] **GCP Project Number:** `<REPLACE_WITH_GCP_PROJECT_NUMBER>`
- [ ] **GCP OAuth Consent Screen configured** with exact App Name, Support Email (`princekumar992651@gmail.com`), Authorized Domain, Homepage URL, Privacy Policy URL, Terms URL, and scope justifications above
- [ ] **Unlisted Demo Video URL:** `<REPLACE_WITH_DEMO_VIDEO_URL>` *(includes 2–3s pause on OAuth consent screen with `client_id` visible in URL bar)*
- [ ] **Submit Google OAuth Verification** in GCP Console + **Submit YouTube API Services Audit Form** (https://support.google.com/youtube/contact/yt_api_form)
- [ ] After approval, set `is_verified_app = true` in Supabase `channels` table so new uploads publish as `public` instead of `private`
