import json

import cv2
import numpy as np

COURT_COLOR = (0, 255, 255)  # yellow, as (blue, green, red)
LAYOUT_SIZE = (96, 64)  # the court region is shrunk to this size (width, height) before comparing


def load_court(path):
    # Reads the court corners saved by tools/select_court_points.py.
    # Returns a dictionary: corner name -> [x, y]
    with open(path) as f:
        court = json.load(f)
    names = ("far left", "far right", "near right", "near left")
    if set(court) != set(names):
        raise ValueError("Court JSON must contain the four named corners in the calibration guide")
    points = np.asarray([court[name] for name in names], dtype=np.float32)
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError("Court corners must be four finite [x, y] coordinates")
    if not cv2.isContourConvex(points) or cv2.contourArea(points) <= 0:
        raise ValueError("Court corners must form a nondegenerate convex quadrilateral")
    return {name: court[name] for name in names}


def draw_court(frame, court, names=True):
    # Draws the court outline and its named corners on the frame.
    #   court = corner name -> [x, y]
    #   names = False draws the corners without their names (cleaner, for the broadcast view)
    outline = np.array(list(court.values()), np.int32)
    cv2.polylines(frame, [outline], True, COURT_COLOR, 3)
    for name, (x, y) in court.items():
        cv2.circle(frame, (x, y), 8, COURT_COLOR, -1)
        if names:
            cv2.putText(frame, name, (x + 12, y - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.9, COURT_COLOR, 2)


def get_feet(x1, y1, x2, y2):
    # Where a person touches the ground: the bottom centre of their box.
    # We test the feet, not the box centre, because the head of a far player
    # can be outside the court outline while the feet are inside.
    return ((x1 + x2) // 2, y2)


def is_on_court(court, point):
    # True when the point (x, y) is inside the court outline (or exactly on its edge).
    outline = np.array(list(court.values()), np.int32)
    return cv2.pointPolygonTest(outline, point, False) >= 0


def court_layout(frame, court):
    # A small black-and-white "fingerprint" of what is inside the court outline:
    # where the lines, the net and the walls are. Colour is left out on purpose,
    # because the blue changes a little between venues and lighting.
    if frame is None:
        raise ValueError("Reference image could not be read; check court_reference.jpg")
    outline = np.array(list(court.values()), np.int32)
    x, y, w, h = cv2.boundingRect(outline)
    if x < 0 or y < 0 or x + w > frame.shape[1] or y + h > frame.shape[0]:
        raise ValueError("Court calibration is outside the image; recalibrate for this video")

    # Cut out the court area and shrink it, so small details (players, ball) hardly matter.
    gray = cv2.cvtColor(frame[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, LAYOUT_SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)

    # Keep only the pixels inside the court outline (shrunk the same way).
    small_outline = ((outline - [x, y]) * [LAYOUT_SIZE[0] / w, LAYOUT_SIZE[1] / h]).astype(np.int32)
    mask = np.zeros((LAYOUT_SIZE[1], LAYOUT_SIZE[0]), np.uint8)
    cv2.fillPoly(mask, [small_outline], 255)
    pixels = small[mask > 0]

    # Remove overall brightness and contrast, so a darker or brighter broadcast still matches.
    pixels = pixels - pixels.mean()
    return pixels / (np.linalg.norm(pixels) + 1e-6)


def court_view_score(frame, court, reference_layout):
    # How much this frame's court area looks like the reference frame's court area.
    # About 1 = same camera view, about 0 = something unrelated (close-up, crowd, logo).
    return float(np.dot(court_layout(frame, court), reference_layout))
