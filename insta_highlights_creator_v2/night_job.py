import os
import sys
import time
import subprocess
import datetime

RECORDING_DIR = "/mnt/e/20261012_Insta360"
SDK_LIB = "/usr/lib/wsl/lib:/home/me/repos/helpful-agents/insta_highlights_creator_v2/thirdParty/insta360Sdk/lib"
STITCHER_BIN = "/home/me/repos/helpful-agents/insta_highlights_creator_v2/build/stitcher"
MODELS_DIR = "/home/me/repos/helpful-agents/insta_highlights_creator_v2/thirdParty/insta360Sdk/models/"
SPATIAL_MEDIA_PY = "/home/me/repos/spatial-media/spatialmedia"

INPUT_FILES = [
    ("VID_20261012_152259_00_001.insv", "VID_20261012_152259_00_001_360.mp4"),
    ("VID_20261012_152259_00_002.insv", "VID_20261012_152259_00_002_360.mp4"),
    ("VID_20261012_152259_00_003.insv", "VID_20261012_152259_00_003_360.mp4")
]

FINAL_MERGED_FILE = "20261012_JAP_Kitefoil_Full_Session_360.mp4"

STOP_HOUR = 6
STOP_MINUTE = 30

def should_stop():
    now = datetime.datetime.now()
    cutoff = now.replace(hour=STOP_HOUR, minute=STOP_MINUTE, second=0, microsecond=0)
    return now >= cutoff

def stitch_file(insv_name, mp4_name):
    input_path = os.path.join(RECORDING_DIR, insv_name)
    output_raw = os.path.join(RECORDING_DIR, mp4_name.replace(".mp4", "_raw.mp4"))
    output_final = os.path.join(RECORDING_DIR, mp4_name)

    if os.path.exists(output_final):
        print(f"[SKIP] Final file {output_final} already exists.")
        return True

    print("\n==========================================")
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Stitching {insv_name} with FlowState & DirectionLock...")
    print("==========================================")

    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = SDK_LIB

    cmd = [
        STITCHER_BIN,
        "-inputs", input_path,
        "-output", output_raw,
        "-output_size", "3840x1920",
        "-enable_flowstate",
        "-enable_directionlock",
        "-model_root_dir", MODELS_DIR
    ]

    proc = subprocess.Popen(cmd, env=env)
    
    while proc.poll() is None:
        time.sleep(10)
        if should_stop():
            print(f"\n[PAUSE] 6:30 AM cutoff reached! Stopping stitcher process gracefully to release TV-box CPU/GPU...")
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
            if os.path.exists(output_raw):
                os.remove(output_raw)
            print("Process stopped and temp output cleaned.")
            return False

    if proc.returncode != 0:
        print(f"[ERROR] Stitcher returned exit code {proc.returncode}")
        return False

    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Stitching complete for {insv_name}. Renaming to {output_final}...")
    os.rename(output_raw, output_final)
    return True

def merge_all_chapters():
    final_output_path = os.path.join(RECORDING_DIR, FINAL_MERGED_FILE)
    if os.path.exists(final_output_path):
        print(f"[SKIP] Full merged session {final_output_path} already exists.")
        return

    chapter_paths = [os.path.join(RECORDING_DIR, mp4) for _, mp4 in INPUT_FILES]
    for p in chapter_paths:
        if not os.path.exists(p):
            print(f"[INFO] Chapter {p} not ready yet. Skipping merge for now.")
            return

    print("\n==========================================")
    print("ALL 3 CHAPTERS COMPLETE! MERGING INTO ONE MASTER 360 VIDEO...")
    print("==========================================")

    concat_list_path = os.path.join(RECORDING_DIR, "concat_list.txt")
    with open(concat_list_path, "w") as f:
        for p in chapter_paths:
            f.write(f"file '{p}'\n")

    temp_merged = os.path.join(RECORDING_DIR, "temp_merged_raw.mp4")

    print("Running lossless FFmpeg concat stream copy...")
    concat_cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_list_path,
        "-c", "copy",
        temp_merged
    ]
    subprocess.run(concat_cmd, check=True)
    if os.path.exists(concat_list_path):
        os.remove(concat_list_path)

    print("Injecting Google Spatial 360 metadata into merged file...")
    inject_cmd = [
        "python3", SPATIAL_MEDIA_PY,
        "-i", "-s", "none", "-p", "equirectangular",
        temp_merged, final_output_path
    ]
    subprocess.run(inject_cmd, check=True)
    if os.path.exists(temp_merged):
        os.remove(temp_merged)

    print(f"\n[MASTER FILE READY] {final_output_path}")

def main():
    print("==========================================")
    print("NIGHT STITCH & STABILIZE JOB INITIALIZED")
    print(f"Current Time: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Cutoff Time: {STOP_HOUR}:{STOP_MINUTE:02d} AM")
    print(f"Target Master: {FINAL_MERGED_FILE}")
    print("==========================================")

    for insv_name, mp4_name in INPUT_FILES:
        if should_stop():
            print(f"[STOP] Current time is past {STOP_HOUR}:{STOP_MINUTE:02d} AM. Pausing night job.")
            break
        success = stitch_file(insv_name, mp4_name)
        if not success:
            break

    # If all 3 are completed and we still have time, merge them automatically
    if not should_stop():
        merge_all_chapters()

    print(f"\nNight job finished/paused at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
