#!/usr/bin/env python3
"""
upload.py
Automated YouTube Video Uploader via YouTube Data API v3.
Features:
- Resumable video upload with progress display
- Scheduled publishing (e.g., midnight release)
- Automatic playlist assignment (e.g., 'dock-start pump foil')
- GPS location & recording date extraction from clip metadata
- Token caching and automatic token refresh
- Windows / WSL browser launching support
"""

import argparse
import json
import os
import subprocess
import sys
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path

from extract_metadata import extract_video_metadata

# Required YouTube Data API scopes
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


def register_wsl_browser():
    """Registers Windows default browser if running under WSL."""
    cmd_exe = "/mnt/c/Windows/System32/cmd.exe"
    if os.path.exists(cmd_exe):
        class WindowsDefaultBrowser(webbrowser.BaseBrowser):
            def open(self, url, new=0, autoraise=True):
                try:
                    # Escape '&' for cmd.exe
                    escaped_url = url.replace("&", "^&")
                    subprocess.Popen([cmd_exe, "/c", "start", "", escaped_url])
                    return True
                except Exception:
                    return False

        webbrowser.register("windows-cmd-browser", None, WindowsDefaultBrowser())
        try:
            webbrowser.get("windows-cmd-browser")
        except Exception:
            pass


def get_authenticated_service(client_secrets_file: str, token_file: str):
    """
    Authenticates with YouTube API using OAuth 2.0.
    Caches and refreshes credentials in token_file.
    """
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        print("Error: Missing Google API dependencies.")
        print("Please install requirements: pip install -r requirements.txt")
        sys.exit(1)

    creds = None
    if os.path.exists(token_file):
        try:
            creds = Credentials.from_authorized_user_file(token_file, SCOPES)
        except Exception as e:
            print(f"Warning: Could not read token file ({e}), re-authenticating...")
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Refreshing expired YouTube OAuth token...")
            try:
                creds.refresh(Request())
            except Exception as e:
                print(f"Token refresh failed: {e}. Re-authenticating...")
                creds = None

        if not creds:
            if not os.path.exists(client_secrets_file):
                print(f"Error: Client secrets file '{client_secrets_file}' not found.")
                print("Download client_secrets.json from Google Cloud Console and place it in this folder.")
                sys.exit(1)

            print(f"\nStarting OAuth authentication using {client_secrets_file}...")
            register_wsl_browser()
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
            creds = flow.run_local_server(port=0, prompt="consent")

        # Save credentials for future runs
        with open(token_file, "w", encoding="utf-8") as token_out:
            token_out.write(creds.to_json())
        print(f"OAuth credentials saved to {token_file}")

    return build("youtube", "v3", credentials=creds)


def calculate_midnight_iso() -> str:
    """
    Calculates midnight tonight (end of today / start of tomorrow 00:00:00)
    in the local timezone and returns the UTC ISO 8601 string.
    """
    now_local = datetime.now().astimezone()
    # Midnight tonight = next day 00:00:00
    midnight_local = (now_local + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    midnight_utc = midnight_local.astimezone(timezone.utc)
    return midnight_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def find_or_create_playlist(youtube, playlist_title: str) -> str:
    """
    Finds a playlist matching playlist_title (case-insensitive) or creates it.
    Returns the playlist ID.
    """
    print(f"Checking playlists for '{playlist_title}'...")
    request = youtube.playlists().list(part="snippet", mine=True, maxResults=50)
    while request:
        response = request.execute()
        for item in response.get("items", []):
            title = item["snippet"]["title"]
            if title.strip().lower() == playlist_title.strip().lower():
                print(f"Found existing playlist: '{title}' (ID: {item['id']})")
                return item["id"]
        request = youtube.playlists().list_next(request, response)

    # Not found, create new
    print(f"Playlist '{playlist_title}' not found. Creating it...")
    body = {
        "snippet": {
            "title": playlist_title,
            "description": f"Playlist for {playlist_title}",
        },
        "status": {"privacyStatus": "public"},
    }
    create_req = youtube.playlists().insert(part="snippet,status", body=body)
    res = create_req.execute()
    new_id = res["id"]
    print(f"Created playlist '{playlist_title}' (ID: {new_id})")
    return new_id


def add_video_to_playlist(youtube, playlist_id: str, video_id: str):
    """
    Adds a video to the specified playlist.
    """
    body = {
        "snippet": {
            "playlistId": playlist_id,
            "resourceId": {"kind": "youtube#video", "videoId": video_id},
        }
    }
    try:
        youtube.playlistItems().insert(part="snippet", body=body).execute()
        print(f"Added video {video_id} to playlist {playlist_id}")
    except Exception as e:
        print(f"Warning: Failed to add video to playlist: {e}")


def upload_video(
    youtube,
    file_path: str,
    title: str,
    description: str,
    tags: list,
    visibility: str = "public",
    schedule: str = None,
    recording_details: dict = None,
    category_id: str = "17",  # 17 = Sports
) -> str:
    """
    Performs chunked resumable upload to YouTube.
    """
    from googleapiclient.http import MediaFileUpload

    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    print(f"\nUploading '{file_path}' ({file_size_mb:.2f} MB)...")
    print(f"Title: {title}")

    status_dict = {
        "selfDeclaredMadeForKids": False,
    }

    if schedule:
        # Scheduled release requires privacyStatus='private' with publishAt set
        publish_at_iso = calculate_midnight_iso() if schedule == "midnight" else schedule
        status_dict["privacyStatus"] = "private"
        status_dict["publishAt"] = publish_at_iso
        print(f"Scheduled release time: {publish_at_iso} (will automatically become public)")
    else:
        status_dict["privacyStatus"] = visibility

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags or [],
            "categoryId": category_id,
        },
        "status": status_dict,
    }

    if recording_details:
        body["recordingDetails"] = recording_details

    # 4MB chunks
    media = MediaFileUpload(
        file_path, chunksize=1024 * 1024 * 4, resumable=True, mimetype="video/*"
    )

    parts = "snippet,status"
    if recording_details:
        parts += ",recordingDetails"

    insert_request = youtube.videos().insert(
        part=parts,
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = insert_request.next_chunk()
        if status:
            progress = int(status.progress() * 100)
            print(f"Upload progress: {progress}%", end="\r", flush=True)

    print("\nUpload complete!")
    video_id = response["id"]
    return video_id


def main():
    parser = argparse.ArgumentParser(description="Upload video to YouTube with metadata")
    parser.add_argument("--file", "-f", help="Path to video file to upload")
    parser.add_argument("--config", "-c", default="config.json", help="Path to JSON configuration file")
    parser.add_argument("--clip-meta", help="Optional source clip path to extract GPS/date from")
    parser.add_argument("--title", help="Override video title")
    parser.add_argument("--description", help="Override description")
    parser.add_argument("--playlist", help="Override playlist title")
    parser.add_argument("--schedule", choices=["midnight", "none"], help="Schedule release (default: from config)")
    parser.add_argument("--visibility", choices=["public", "unlisted", "private"], help="Privacy status")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without uploading")
    args = parser.parse_args()

    # Load configuration
    config = {}
    config_path = args.config if os.path.exists(args.config) else "config.sample.json"
    if os.path.exists(config_path):
        print(f"Loading configuration from {config_path}...")
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
    else:
        print("Warning: No config.json or config.sample.json found. Using defaults.")

    video_file = args.file or config.get("video_file")
    if not video_file:
        print("Error: No video file specified. Use --file <path> or define 'video_file' in config.json")
        sys.exit(1)

    if not os.path.exists(video_file):
        print(f"Error: Video file not found: {video_file}")
        sys.exit(1)

    title = args.title or config.get("title", "Pump Foil Session")
    description = args.description or config.get("description", "")
    tags = config.get("tags", ["pump foil", "hydrofoil", "dock start"])
    playlist_title = args.playlist or config.get("playlist_title")
    schedule = args.schedule or config.get("schedule", "midnight")
    visibility = args.visibility or config.get("visibility", "public")
    if schedule == "none":
        schedule = None

    # Extract location and recording date
    clip_for_meta = args.clip_meta or video_file
    loc_desc = config.get("default_location_description", "Mississauga Promenade Yacht Club, Lake Ontario")
    recording_details = {}
    if config.get("extract_location_from_clip", True):
        print(f"Extracting metadata from clip: {clip_for_meta}...")
        recording_details = extract_video_metadata(clip_for_meta, loc_desc)

    if args.dry_run:
        print("\n=== DRY RUN SUMMARY ===")
        print(f"File: {video_file}")
        print(f"Title: {title}")
        print(f"Playlist: {playlist_title}")
        print(f"Schedule: {schedule}")
        print(f"Visibility: {visibility}")
        print(f"Recording Details: {json.dumps(recording_details, indent=2)}")
        print("Description Preview:\n" + description[:150] + "...")
        return

    # Authenticate
    client_secrets = config.get("client_secrets_file", "client_secrets.json")
    token_file = config.get("token_file", "token.json")
    youtube = get_authenticated_service(client_secrets, token_file)

    # Upload
    video_id = upload_video(
        youtube=youtube,
        file_path=video_file,
        title=title,
        description=description,
        tags=tags,
        visibility=visibility,
        schedule=schedule,
        recording_details=recording_details,
    )

    video_url = f"https://youtu.be/{video_id}"
    print(f"\nSuccessfully published video: {video_url}")

    # Add to playlist if configured
    if playlist_title:
        try:
            p_id = find_or_create_playlist(youtube, playlist_title)
            add_video_to_playlist(youtube, p_id, video_id)
        except Exception as e:
            print(f"Warning: Could not add to playlist '{playlist_title}': {e}")

    print("\nSummary:")
    print(f"• YouTube URL: {video_url}")
    print(f"• Video ID: {video_id}")
    if schedule:
        print(f"• Release Status: Scheduled for {calculate_midnight_iso() if schedule == 'midnight' else schedule}")
    else:
        print(f"• Visibility: {visibility}")


if __name__ == "__main__":
    main()
