"""
extract_metadata.py
Extracts GPS location and recording timestamp from video file metadata using ffprobe.
Supports QuickTime / MP4 ISO 6709 standard location strings.
"""

import json
import re
import subprocess
from datetime import datetime
from typing import Dict, Optional, Tuple


def parse_iso6709(iso_str: str) -> Optional[Tuple[float, float, Optional[float]]]:
    """
    Parses an ISO 6709 coordinate string like:
      +43.5678-079.5568+076.173/
      +43.5678-079.5568/
    Returns (latitude, longitude, altitude) as floats.
    """
    if not iso_str:
        return None

    clean = iso_str.strip().rstrip("/")
    match = re.match(
        r"^([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)(?:([+-]\d+(?:\.\d+)?))?$", clean
    )
    if not match:
        return None

    lat = float(match.group(1))
    lon = float(match.group(2))
    alt = float(match.group(3)) if match.group(3) else None
    return lat, lon, alt


def extract_video_metadata(
    video_path: str, location_description: Optional[str] = None
) -> Dict:
    """
    Invokes ffprobe to extract recording date and location details.
    Returns a dictionary suitable for YouTube's `recordingDetails`.
    """
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        video_path,
    ]

    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, text=True)
        data = json.loads(res.stdout)
    except Exception as e:
        print(f"Warning: Failed to run ffprobe on {video_path}: {e}")
        return {}

    format_data = data.get("format", {})
    tags = format_data.get("tags", {})

    # Check streams if not in format tags
    if not tags:
        for stream in data.get("streams", []):
            if stream.get("tags"):
                tags = stream.get("tags")
                break

    # 1. Location
    location_str = (
        tags.get("com.apple.quicktime.location.ISO6709")
        or tags.get("location")
        or tags.get("location-eng")
    )

    recording_details = {}
    if location_str:
        parsed = parse_iso6709(location_str)
        if parsed:
            lat, lon, alt = parsed
            loc_dict = {"latitude": lat, "longitude": lon}
            if alt is not None:
                loc_dict["altitude"] = alt
            recording_details["location"] = loc_dict
            print(f"Extracted GPS from clip: Lat={lat}, Lon={lon}, Alt={alt}")

    if location_description:
        recording_details["locationDescription"] = location_description

    # 2. Recording Date
    creation_time = tags.get("creation_time") or tags.get("date")
    if creation_time:
        # Standardize ISO 8601 string
        try:
            # Handle Z or timezone
            dt = datetime.fromisoformat(creation_time.replace("Z", "+00:00"))
            recording_details["recordingDate"] = dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            print(f"Extracted Recording Date: {recording_details['recordingDate']}")
        except Exception:
            recording_details["recordingDate"] = creation_time

    return recording_details


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        path = sys.argv[1]
        desc = sys.argv[2] if len(sys.argv) > 2 else "Promenade, Mississauga"
        details = extract_video_metadata(path, desc)
        print("Resulting recordingDetails:")
        print(json.dumps(details, indent=2))
    else:
        print("Usage: python3 extract_metadata.py <video_path> [location_description]")
