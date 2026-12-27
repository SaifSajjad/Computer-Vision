import cv2
import numpy as np

# A padel court is 10 m wide and 20 m long. The service lines are 6.95 m from the net,
# so 3.05 m from each back wall.
COURT_WIDTH = 10
COURT_LENGTH = 20
SERVICE_LINE = 3.05

PIXELS_PER_METRE = 14  # size of the mini map: 10 m x 20 m becomes 140 x 280 pixels
MARGIN = 12  # space between the mini map and the edge of the video
MAP_COLOR = (140, 90, 30)  # dark blue court, as (blue, green, red)
LINE_COLOR = (255, 255, 255)
DOT_COLOR = (0, 255, 0)


def court_matrix(court):
    # The 3 x 3 matrix that turns a pixel in the video into a position on the court, in metres.
    # It is worked out from the 4 corners: where each one is in the picture, and where it is
    # on the real court. The corners must be in the same order as in court_points.json.
    #   far left (0, 0)    far right (10, 0)
    #   near left (0, 20)  near right (10, 20)
    pixels = np.float32([court["far left"], court["far right"], court["near right"], court["near left"]])
    metres = np.float32([[0, 0], [COURT_WIDTH, 0], [COURT_WIDTH, COURT_LENGTH], [0, COURT_LENGTH]])
    return cv2.getPerspectiveTransform(pixels, metres)


def to_metres(matrix, point):
    # Where a pixel (x, y) of the video is on the court: (metres from the left wall, metres from the far wall).
    x, y = cv2.perspectiveTransform(np.float32([[point]]), matrix)[0, 0]
    return float(x), float(y)


def minimap_point(frame, position):
    # Where a position (x, y) in metres is on the mini map drawn by draw_minimap(), in pixels.
    left = frame.shape[1] - COURT_WIDTH * PIXELS_PER_METRE - 2 * MARGIN
    top = 2 * MARGIN
    x = min(max(position[0], 0), COURT_WIDTH)
    y = min(max(position[1], 0), COURT_LENGTH)
    return int(left + x * PIXELS_PER_METRE), int(top + y * PIXELS_PER_METRE)


def draw_minimap(frame, positions, labels=None, missing=None, colors=None, bands=None):
    # Draws a top-down court in the top right corner of the frame, with one dot per position.
    #   positions = list of (x, y) in metres, from to_metres()
    #   labels    = optional text for each dot, for example the player's number
    #   missing   = optional True / False for each dot: True draws a ring instead of a dot
    #   colors    = optional colour for each dot, for example the player's team colour
    #   bands     = optional list of (y from, y to, colour): strips across the court, drawn under the lines
    width = COURT_WIDTH * PIXELS_PER_METRE
    length = COURT_LENGTH * PIXELS_PER_METRE
    left = frame.shape[1] - width - 2 * MARGIN
    top = 2 * MARGIN

    def to_map(x, y):
        # metres -> pixel on the mini map
        return int(left + x * PIXELS_PER_METRE), int(top + y * PIXELS_PER_METRE)

    # The court and its lines: outline, net, the two service lines, and the centre line between them.
    cv2.rectangle(frame, (left - 6, top - 6), (left + width + 6, top + length + 6), (30, 30, 30), -1)
    cv2.rectangle(frame, to_map(0, 0), to_map(COURT_WIDTH, COURT_LENGTH), MAP_COLOR, -1)
    for y_from, y_to, band_color in bands or []:
        cv2.rectangle(frame, to_map(0, y_from), to_map(COURT_WIDTH, y_to), band_color, -1)
    cv2.rectangle(frame, to_map(0, 0), to_map(COURT_WIDTH, COURT_LENGTH), LINE_COLOR, 1)
    cv2.line(frame, to_map(0, COURT_LENGTH / 2), to_map(COURT_WIDTH, COURT_LENGTH / 2), LINE_COLOR, 2)
    for y in (SERVICE_LINE, COURT_LENGTH - SERVICE_LINE):
        cv2.line(frame, to_map(0, y), to_map(COURT_WIDTH, y), LINE_COLOR, 1)
    cv2.line(
        frame,
        to_map(COURT_WIDTH / 2, SERVICE_LINE),
        to_map(COURT_WIDTH / 2, COURT_LENGTH - SERVICE_LINE),
        LINE_COLOR,
        1,
    )

    for i, (x, y) in enumerate(positions):
        # Keep the dot on the map, even if the feet are a little outside the court.
        x = min(max(x, 0), COURT_WIDTH)
        y = min(max(y, 0), COURT_LENGTH)
        color = colors[i] if colors is not None else DOT_COLOR
        if missing is not None and missing[i]:
            # Not found in this frame: a ring where the player was last seen.
            cv2.circle(frame, to_map(x, y), 6, color, 2)
        else:
            cv2.circle(frame, to_map(x, y), 6, color, -1)
            cv2.circle(frame, to_map(x, y), 6, (0, 0, 0), 1)
        if labels is not None:
            dot_x, dot_y = to_map(x, y)
            cv2.putText(frame, str(labels[i]), (dot_x + 8, dot_y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
            cv2.putText(frame, str(labels[i]), (dot_x + 8, dot_y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, LINE_COLOR, 1)
