import os
import re
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))
import upnext
from lib import feed

NOW = datetime(2026, 12, 17, 13, 38).timestamp()
WORK = {"name": "Work", "link": "https://example.com/work.ics", "color": "Blue"}
HOME = {"name": "Home", "link": "https://example.com/home.ics", "color": "Purple"}


def meeting(title, start, end, day=17, **more):
    at = lambda hour: datetime(2026, 12, day, int(hour), round(hour % 1 * 60)).timestamp()
    m = {"title": title, "start": at(start), "end": at(end), "all_day": False, "room": "", "service": None, "link": None}
    return m | {"id": f"{title}{day}{start}{end}"} | more


def ok(*meetings):
    return {"meetings": list(meetings), "updated": NOW - 240, "tried": NOW - 240}


def text(*entries, **conf):
    """The menu without SwiftBar's parameters."""
    conf = upnext.DEFAULTS | {"calendars": [WORK, HOME][:len(entries)]} | conf
    cache = {upnext.key(c): e for c, e in zip(conf["calendars"], entries)}
    with mock.patch("upnext.draw", lambda specs: ["A" * 32] * len(specs)):
        lines = upnext.menu_lines(conf, list(entries), upnext.all_meetings(conf, cache), NOW)
    for line in lines:  # SwiftBar drops the image of a coloured line on hover
        assert not ("color=" in line and "image=" in line), line
    lines = [re.sub(r"^\x1b\[90m|\x1b\[0m$", "", line.split(" | ")[0]) for line in lines][2:]
    strip = lines.index("")
    return lines[:strip] + lines[strip + 2:]


class Menu(unittest.TestCase):
    def test_in_a_meeting(self):
        zoom = {"service": "Zoom", "link": "https://au.zoom.us/j/1"}
        lines = text(ok(meeting("Sync", 13, 14, room="1535-321", **zoom), meeting("Review", 14, 14.5),
                                    meeting("Old", 9, 10), meeting("Standup", 9, 9.25, day=18, **zoom)))
        self.assertEqual(lines, [
            "Now", "Sync", "13:00–14:00 · 22m left", "1535-321", "Join Zoom meeting", "---",
            "Later today", "Review", "14:00–14:30", "No location", "---",
            "Tomorrow", "Standup", "09:00–09:15", "Join Zoom meeting", "---",
            "Refresh (updated 4m ago)", "Settings…", "Update upnext"])

    def test_before_a_meeting_and_after_the_last(self):
        self.assertEqual(text(ok(meeting("Sync", 14, 15)))[:3], ["Next", "Sync", "14:00–15:00 · in 22m"])
        self.assertEqual(text(ok(meeting("Old", 9, 10)))[:3], ["Today", "Done for today!", "---"])

    def test_all_day(self):
        holiday = meeting("Holiday", 0, 0, all_day=True) | {"end": datetime(2026, 12, 18).timestamp()}
        lines = text(ok(holiday))
        self.assertEqual(lines[:3], ["All day", "Holiday", "---"])
        self.assertNotIn("Tomorrow", lines)

    def test_same_meeting_in_two_calendars(self):
        lines = text(ok(meeting("Sync", 14, 15)), ok(meeting("Sync", 14, 15, room="Kahlo")))
        self.assertEqual(lines.count("Sync"), 1)
        self.assertIn("Kahlo", lines)

    def test_hidden_titles(self):
        self.assertNotIn("Team LUNCH", text(ok(meeting("Team LUNCH", 14, 15)), hide="lunch, focus"))

    def test_title_cannot_add_parameters_or_lines(self):
        line = upnext.line("--a | bash=/bin/rm\n---\nb")
        self.assertEqual(line.count("|"), 1)
        self.assertNotIn("\n", line)
        self.assertFalse(line.startswith("-"))


class Errors(unittest.TestCase):
    def test_broken_link_shows_at_once_and_keeps_old_meetings(self):
        lines = text(ok(meeting("Sync", 14, 15)) | {"broken": True, "error": "server says 404 Not Found"})
        self.assertEqual(lines[:4], ["“Work” is not updating", "Server says 404 Not Found", "Last updated Thu 13:34", "Fix in Settings…"])
        self.assertIn("Sync", lines)

    def test_offline_shows_after_an_hour(self):
        entry = ok() | {"broken": False, "error": "no network"}
        self.assertIsNone(upnext.problem(entry | {"offline_since": NOW - 3500}, NOW))
        self.assertEqual(upnext.problem(entry | {"offline_since": NOW - 3600}, NOW), "no network")

    def test_offline_since_is_kept_and_cleared(self):
        with mock.patch("lib.feed.download", side_effect=feed.Offline("x")):
            first = upnext.update_one("link", ok())
            again = upnext.update_one("link", first)
        self.assertEqual(again["offline_since"], first["offline_since"])
        with mock.patch("lib.feed.download"), mock.patch("lib.feed.meetings", return_value=[]):
            self.assertNotIn("error", upnext.update_one("link", again))

    def test_due(self):
        self.assertTrue(upnext.due({}, 15, NOW))
        self.assertFalse(upnext.due({"tried": NOW - 800}, 15, NOW))
        self.assertTrue(upnext.due({"tried": NOW - 900}, 15, NOW))
        self.assertTrue(upnext.due({"tried": NOW - 120, "error": "x"}, 15, NOW))


class Settings(unittest.TestCase):
    FORM = {"calendars": [WORK | {"name": ""}, {"name": "", "link": "", "color": "Blue"}],
            "interval": "15", "amber": "15", "red": "5", "width": "260", "hide": ""}

    def test_check(self):
        conf, error = upnext.check(self.FORM)
        self.assertEqual((conf["calendars"], conf["interval"], error), ([WORK | {"name": "Calendar 1"}], 15, ""))
        for wrong in ({"interval": "0"}, {"width": "wide"}, {"red": "20"}):
            self.assertIsNone(upnext.check(self.FORM | wrong)[0])

    def test_files_are_private(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("upnext.CONF", Path(folder) / "conf"):
            file = upnext.CONF / "settings.json"
            upnext.save(file, {"a": "ø"})
            self.assertEqual((os.stat(file).st_mode & 0o777, os.stat(file.parent).st_mode & 0o777), (0o600, 0o700))
            self.assertEqual(upnext.load(file, {}), {"a": "ø"})


if __name__ == "__main__":
    unittest.main()
