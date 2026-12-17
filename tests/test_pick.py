import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from lib.pick import pill, short

SETTINGS = {"amber": 15, "red": 5}
MIDNIGHT = 24 * 60


def show(*meetings, now=720, error=False):
    """Meetings as (title, start, end) in minutes of the day. Gives icon, color, text and the next meeting."""
    p = pill([{"title": t, "start": a * 60, "end": b * 60} for t, a, b in meetings], now * 60, MIDNIGHT * 60, SETTINGS, error)
    return p["icon"], p["color"], " ".join(filter(None, (p["title"], p["extra"], p["time"]))), (p["next"], p["next_color"]) if p["next"] else None


class Pill(unittest.TestCase):
    def test_before_a_meeting(self):
        self.assertEqual(show(("A", 800, 830)), ("clock", "grey", "A 1h 20m", None))
        self.assertEqual(show(("A", 736, 800)), ("clock", "grey", "A 16m", None))
        self.assertEqual(show(("A", 735, 800)), ("bell", "amber", "A 15m", None))
        self.assertEqual(show(("A", 725, 800)), ("bell", "red", "A 5m", None))

    def test_in_a_meeting(self):
        a = ("A", 700, 758)
        self.assertEqual(show(a), ("bubble", "grey", "A 38m", None))
        self.assertEqual(show(a, ("B", 788, 800)), ("bubble", "grey", "A 38m", ("1h 8m", "grey")))
        self.assertEqual(show(a, ("B", 789, 800)), ("bubble", "grey", "A 38m", None))
        self.assertEqual(show(a, ("B", 732, 800)), ("bubble", "grey", "A 38m", ("12m", "amber")))

    def test_ending(self):
        self.assertEqual(show(("A", 700, 724)), ("hourglass", "amber", "A 4m", None))
        self.assertEqual(show(("A", 700, 724), ("B", 724, 800)), ("hourglass", "amber", "A 4m", ("4m", "red")))

    def test_changes_over_exactly_on_time(self):
        self.assertEqual(show(("A", 700, 720), ("B", 720, 750)), ("bubble", "grey", "B 30m", None))

    def test_two_at_once_shows_the_latest(self):
        self.assertEqual(show(("A", 600, 900), ("B", 700, 758)), ("bubble", "grey", "B +1 38m", None))

    def test_nothing_left(self):
        free = ("moon", "grey", "Meeting-free zone", None)
        self.assertEqual(show(), free)
        self.assertEqual(show(("A", 600, 700), ("Tomorrow", 1500, 1530)), free)

    def test_error(self):
        self.assertEqual(show(("A", 800, 830), error=True), ("triangle", "red", "A 1h 20m", None))
        self.assertEqual(show(error=True), ("triangle", "red", "Calendar error", None))

    def test_short(self):
        self.assertEqual([short(n) for n in (1, 59, 60, 61, 125)], ["1m", "59m", "1h", "1h 1m", "2h 5m"])


if __name__ == "__main__":
    unittest.main()
