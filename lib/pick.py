"""Decides what the pill shows. Times are in epoch seconds."""
import math

ENDING = 5        # minutes left when the hourglass shows
NEXT_WITHIN = 30  # minutes after the current meeting in which the next one is worth showing


def minutes(seconds):
    return math.ceil(seconds / 60)


def short(mins):
    if mins < 60:
        return f"{mins}m"
    return f"{mins // 60}h" + (f" {mins % 60}m" if mins % 60 else "")


def urgency(mins, settings):
    return "red" if mins <= settings["red"] else "amber" if mins <= settings["amber"] else "grey"


def pill(meetings, now, midnight, settings, error=False):
    """meetings: without all-day ones. midnight: the end of today."""
    current = [m for m in meetings if m["start"] <= now < m["end"]]
    coming = sorted((m for m in meetings if now < m["start"] < midnight), key=lambda m: m["start"])
    p = {"icon": "moon", "color": "grey", "title": "Meeting-free zone", "extra": "", "time": "", "next": "", "next_color": "grey"}
    if current:
        m = max(current, key=lambda m: (m["start"], -m["end"]))
        left = minutes(m["end"] - now)
        p.update(icon="hourglass" if left <= ENDING else "bubble", color="amber" if left <= ENDING else "grey",
                 title=m["title"], extra=f"+{len(current) - 1}" if len(current) > 1 else "", time=short(left))
        if coming and coming[0]["start"] <= m["end"] + NEXT_WITHIN * 60:
            wait = minutes(coming[0]["start"] - now)
            p.update(next=short(wait), next_color=urgency(wait, settings))
    elif coming:
        wait = minutes(coming[0]["start"] - now)
        color = urgency(wait, settings)
        p.update(icon="clock" if color == "grey" else "bell", color=color, title=coming[0]["title"], time=short(wait))
    elif error:
        p["title"] = "Calendar error"
    if error:
        p.update(icon="triangle", color="red")
    return p
