
import cv2
from ultralytics import YOLO

VIDEO_PATH = "videos/Cctv Resturant Demo.mp4"
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen

model = YOLO("models/yolo11l.pt")

cap = cv2.VideoCapture(VIDEO_PATH)


while True:
    # Read the next frame of the video.
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    # Run YOLO on the frame. We get one result back for each image we pass in.
    results = model(frame, verbose=False)
    result = results[0]

    # result.plot() draws every box, class name and confidence on a copy of the frame.
    annotated = result.plot()
    annotated_resized = cv2.resize(annotated, DISPLAY_SIZE)

    cv2.imshow("Part 1 - YOLO basics (press Q to quit)",annotated_resized)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
