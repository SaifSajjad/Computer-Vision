import sys
sys.path.append(".")  # so Python can find the utils folder in the project root

import socket
import threading
import time

import cv2
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from utils import database
from utils.pipeline import run_pipeline

VIDEO_PATH = "videos/Cctv Resturant Demo.mp4"
WEB_FOLDER = "phase_3/web/step_3"  # index.html, style.css and app.js live here
PORT = 8000
JPEG_QUALITY = 80      # 0-100. Lower = smaller pictures, faster over Wi-Fi, but blurrier
SNAPSHOT_SECONDS = 5   # NEW: how often we write down how busy the restaurant is

app = FastAPI()

# Shared between the video thread (writes) and the web server (reads), as in step 2.
latest = {"jpeg": None, "number": 0, "info": None, "processing_fps": 0}
server_started = time.time()


def save_finished_visits(info, visits):
    # NEW in step 3. Compares every table with what we knew about it a moment ago.
    # `visits` remembers the tables that have guests right now: table name -> guests and time seated.
    # When a table that had guests is free again, the visit is over and goes into the database.
    for name, table in info["tables"].items():
        if table["occupied"] and table["guests"] > 0:
            visits[name] = {"guests": table["guests"], "seconds": table["seconds"]}
        elif not table["occupied"] and name in visits:
            visit = visits.pop(name)
            database.save_visit(name, visit["seconds"], visit["guests"])


def process_video():
    # Runs in the background for as long as the server is running.
    # When the video ends we start it again from the beginning.
    while True:
        started = time.time()
        last_second = int(started)
        frames_this_second = 0
        last_snapshot = started
        visits = {}  # the visits that are going on right now

        for frame_count, (frame, info) in enumerate(run_pipeline(VIDEO_PATH), start=1):
            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            latest["jpeg"] = jpeg.tobytes()
            latest["info"] = info
            latest["number"] += 1

            # NEW: write finished visits to the database, and a snapshot every few seconds.
            save_finished_visits(info, visits)
            if time.time() - last_snapshot >= SNAPSHOT_SECONDS:
                database.save_snapshot(info["occupied_tables"], info["guests"])
                last_snapshot = time.time()

            # Once a second, note how many frames we processed in that second.
            frames_this_second += 1
            if int(time.time()) != last_second:
                latest["processing_fps"] = frames_this_second
                frames_this_second = 0
                last_second = int(time.time())

            # If the computer is faster than the video, wait so the video plays at its normal speed.
            ahead = frame_count / info["fps"] - (time.time() - started)
            if ahead > 0:
                time.sleep(ahead)

        # NEW: the recording is over. Guests who were still seated end their visit here,
        # otherwise their visits would never be saved.
        for name, visit in visits.items():
            database.save_visit(name, visit["seconds"], visit["guests"])


def video_frames():
    # Sends the newest frame to one browser, again and again, for as long as the page is open.
    sent = 0
    while True:
        if latest["number"] == sent:
            time.sleep(0.005)  # no new frame yet
            continue
        sent = latest["number"]
        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + latest["jpeg"] + b"\r\n"


def local_address():
    # The address of this computer on the Wi-Fi, so other devices know what to open.
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # nothing is sent, this only picks the right network card
        return s.getsockname()[0]
    except OSError:
        return "localhost"
    finally:
        s.close()


@app.get("/")
def page():
    return FileResponse(f"{WEB_FOLDER}/index.html", headers={"Cache-Control": "no-store"})  # always send the newest page


@app.get("/video")
def video():
    return StreamingResponse(video_frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/stats")
def stats():
    # The live numbers, the same as step 2.
    if latest["info"] is None:
        return {"ready": False}
    return {
        "ready": True,
        **latest["info"],
        "processing_fps": latest["processing_fps"],
        "uptime": int(time.time() - server_started),
        "video": VIDEO_PATH.split("/")[-1],
        "address": f"http://{local_address()}:{PORT}",
    }


@app.get("/visits")
def visits():
    # NEW: the newest finished visits and a summary per table, read from the database.
    return {
        "visits": database.read_visits(50),
        "summary": database.read_table_summary(),
        "saved": database.count_rows(),
    }


@app.get("/history")
def history(minutes: int = 5):
    # NEW: how busy the restaurant was over the last `minutes` minutes (0 = everything saved).
    # The page asks for /history?minutes=60 and FastAPI hands us the 60 as a number.
    return {"minutes": minutes, "snapshots": database.read_snapshots(minutes)}


# style.css and app.js are plain files, served as they are. The address has this step's name in it,
# so the browser never mixes them up with the files of another step it has seen before.
app.mount("/step_3", StaticFiles(directory=WEB_FOLDER), name="static")


if __name__ == "__main__":
    database.create_tables()  # NEW: make sure the database file and its tables exist
    threading.Thread(target=process_video, daemon=True).start()

    print(f"\n  On this computer:      http://localhost:{PORT}")
    print(f"  On the same Wi-Fi:     http://{local_address()}:{PORT}")
    print(f"  Database file:         {database.DB_PATH}\n")

    # host="0.0.0.0" lets other devices on the network connect, not only this computer.
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning", timeout_graceful_shutdown=1)
