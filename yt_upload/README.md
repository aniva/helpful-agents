# YouTube Automated Uploader (`yt_upload`)

Automated YouTube video uploader using the **YouTube Data API v3**.

## Features
- **Resumable uploads** with real-time percentage progress.
- **Scheduled publishing**: Set to release at midnight (or any custom time). Automatically configures `privacyStatus: private` with `publishAt` ISO timestamp.
- **Playlist assignment**: Automatically finds or creates the designated playlist (e.g. `dock-start pump foil`) and adds the video upon upload.
- **GPS Location & Timestamp extraction**: Extracts QuickTime ISO 6709 location coordinates and recording timestamps directly from iPhone clips via `ffprobe` to set YouTube `recordingDetails`.
- **Token caching**: Performs browser OAuth once and caches refreshable credentials in `token.json`.

---

## Google Cloud Console Setup Guide (Step-by-Step)

Here are the exact steps taken in the Google Cloud Console to set up OAuth 2.0 credentials:

### 1. Enable the YouTube Data API
1. Navigate to [Google Cloud Console](https://console.cloud.google.com/).
2. Select your project (e.g. `Terminal-AI-Tools`).
3. Search for **YouTube Data API v3** in the top search bar (or go to **APIs & Services > Library**).
4. Click **Enable**.

### 2. Configure Google Auth Platform / Branding
1. In the left navigation, go to **Google Auth Platform** (or **APIs & Services > OAuth consent screen**).
2. On the **Create branding** screen:
   - **App Information**:
     - *App name*: `PumpFoil Uploader` (or any custom name)
     - *User support email*: Select your Google email from the dropdown
     - Click **Next**.
   - **Audience**:
     - Select **External** (allows personal Google/YouTube accounts to authenticate).
     - Click **Next**.
   - **Contact Information**:
     - *Developer contact information*: Enter your Google email.
     - Click **Next**.
   - **Finish**: Review and click **Create**.

### 3. Add Yourself as a Test User
> [!IMPORTANT]
> Because the OAuth consent screen is in *Testing* mode, Google will block any account not explicitly added as a test user.

1. In the left sidebar, click **Audience**.
2. Scroll down to the **Test users** section.
3. Click **+ Add users**.
4. Enter the **exact Google / Gmail address that owns your YouTube channel**.
5. Click **Save**.

### 4. Create and Download OAuth Client Credentials
1. In the left sidebar, click **Clients** (or go to **Overview** and click **Create OAuth client**).
2. Set **Application type**: `Desktop app`.
3. Set **Name**: `video uploader` (or leave default).
4. Leave *Use this client for an AI-powered agent* unchecked.
5. Click **Create**.
6. In the confirmation popup, click **Download JSON**.
7. Rename the downloaded file to `client_secrets.json` and place it in this folder:
   ```text
   \\wsl.localhost\Ubuntu\home\me\repos\helpful-agents\yt_upload\client_secrets.json
   ```

*(Note: `client_secrets.json`, `token.json`, and `config.json` are listed in `.gitignore` so they are never committed to git).*

---

## Installation

The virtual environment is ready at `.venv`:

```bash
cd /home/me/repos/helpful-agents/yt_upload
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Configuration

Copy `config.sample.json` to `config.json`:

```bash
cp config.sample.json config.json
```

Default parameters:
- **Playlist**: `dock-start pump foil`
- **Visibility**: `public`
- **Schedule**: `midnight` (automatically schedules public release at tonight's midnight)
- **Location**: Extracted from clip metadata (with fallback description)

---

## Usage

### 1. Dry Run (Test metadata extraction and payload without uploading)
```bash
python3 upload.py --file /mnt/e/20261013_iPhone/20261013_Promenade_edited.mp4 --clip-meta /mnt/e/20261009_iPhone/01_IMG_7034.MOV --dry-run
```

### 2. Live Upload
```bash
python3 upload.py --file /mnt/e/20261013_iPhone/20261013_Promenade_edited.mp4 --clip-meta /mnt/e/20261013_iPhone/x_IMG_8646.MOV
```

*(On the first run, a browser tab will open prompting you to log into your Google/YouTube account and authorize the application. Once approved, `token.json` is saved and all future uploads run automatically in the background).*
