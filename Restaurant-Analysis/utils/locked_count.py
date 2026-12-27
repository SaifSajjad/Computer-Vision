from collections import Counter


def update_locked_count(locked, recent_counts, up_frames):
    # Keeps a table's guest count steady. YOLO often misses a sitting guest for a while but almost
    # never invents one, so a count that goes up is usually real and a count that goes down is usually a miss.
    #   locked        = the count we are showing for this table right now
    #   recent_counts = the count of every recent frame, oldest first (as long as the "going down" time)
    #   up_frames     = how many of the newest frames we look at for "going up"
    # Returns the count to show from now on.
    recent = list(recent_counts)

    # Going up is easy: the most common count over the last few seconds is higher than the locked one.
    steady = Counter(recent[-up_frames:]).most_common(1)[0][0]
    if steady > locked:
        return steady

    # Going down is hard: the table did not reach the locked count even once in the whole history.
    highest = max(recent)
    if highest < locked:
        return highest

    return locked
