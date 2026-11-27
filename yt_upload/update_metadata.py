#!/usr/bin/env python3
"""
update_metadata.py
Helper script to update video metadata (title, description, tags) on YouTube.
"""

import argparse
import sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


def update_video(video_id: str, new_title: str = None, new_description: str = None, new_tags: list = None):
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    youtube = build("youtube", "v3", credentials=creds)

    res = youtube.videos().list(part="snippet", id=video_id).execute()
    items = res.get("items", [])
    if not items:
        print(f"Error: Video {video_id} not found.")
        sys.exit(1)

    snippet = items[0]["snippet"]

    if new_title:
        snippet["title"] = new_title
    if new_description:
        snippet["description"] = new_description
    if new_tags:
        snippet["tags"] = new_tags

    body = {"id": video_id, "snippet": snippet}
    update_res = youtube.videos().update(part="snippet", body=body).execute()
    print(f"Successfully updated video: https://youtu.be/{update_res['id']}")
    print(f"Title: {update_res['snippet']['title']}")
    print(f"Description:\n{update_res['snippet']['description']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Update YouTube video snippet")
    parser.add_argument("--video-id", "-id", required=True, help="YouTube video ID")
    parser.add_argument("--title", help="New title")
    parser.add_argument("--description", help="New description")
    parser.add_argument("--desc-file", help="Path to text file containing new description")
    args = parser.parse_args()

    desc = args.description
    if args.desc_file:
        with open(args.desc_file, "r", encoding="utf-8") as f:
            desc = f.read()

    update_video(args.video_id, new_title=args.title, new_description=desc)
