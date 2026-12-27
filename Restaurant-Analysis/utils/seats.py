import math

SEAT_MEMORY = 0.97  # how slowly a seat forgets. Closer to 1 = steadier, but slower to follow a guest who moves


def seat_angle(seat, seat_count):
    # The seats sit in a ring around the table. Seat 0 is at the top (behind the table as the camera
    # sees it) and the rest follow clockwise: with 4 seats that is top, right, bottom, left.
    # The floor plan in the browser draws its seats at exactly these angles.
    return 360 * seat / seat_count - 90


def angle_between(a, b):
    # The smallest turn from angle a to angle b, in degrees (always 0 to 180).
    difference = abs(a - b) % 360
    return min(difference, 360 - difference)


def find_seats(table_center, people_centers, seat_count):
    # Works out which seats the people at one table are sitting on.
    # For each person we take the direction from the middle of the table to the person,
    # then hand out the seats, best match first, so no seat is given to two people.
    # Returns the seat numbers that are taken in this frame.
    table_x, table_y = table_center
    directions = []
    for x, y in people_centers:
        # In a picture y grows downwards, so this angle turns clockwise, the same way as the seats.
        directions.append(math.degrees(math.atan2(y - table_y, x - table_x)))

    # Every possible pairing of a person with a seat, closest pairs first.
    pairs = []
    for person, direction in enumerate(directions):
        for seat in range(seat_count):
            pairs.append((angle_between(direction, seat_angle(seat, seat_count)), person, seat))
    pairs.sort()

    taken = {}  # seat -> person
    seated = set()
    for difference, person, seat in pairs:
        if person not in seated and seat not in taken:
            taken[seat] = person
            seated.add(person)
    return list(taken)


def steady_seats(scores, taken_now, guests):
    # YOLO misses a guest now and then, so the seats of a single frame flicker.
    # Each seat keeps a score that rises while someone is seen on it and fades slowly when not.
    # We show the `guests` seats with the highest scores, which matches the locked guest count.
    #   scores    = one score per seat, changed in place
    #   taken_now = the seats found in this frame
    #   guests    = the locked guest count of the table
    for seat in range(len(scores)):
        seen = 1 if seat in taken_now else 0
        scores[seat] = scores[seat] * SEAT_MEMORY + seen * (1 - SEAT_MEMORY)

    best_first = sorted(range(len(scores)), key=lambda seat: scores[seat], reverse=True)
    return sorted(best_first[:guests])
