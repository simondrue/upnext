import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent.parent))
from lib import feed

NOW = datetime(2026, 12, 17, 12, 0)  # a Thursday


def read(*events, head=""):
    body = "".join(f"BEGIN:VEVENT\nUID:{i}\nDTSTAMP:20260101T000000Z\n{e}\nEND:VEVENT\n" for i, e in enumerate(events))
    text = f"BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:test\n{head}{body}END:VCALENDAR\n"
    return sorted(feed.meetings(text.replace("\n", "\r\n").encode(), NOW), key=lambda m: m["start"])


def at(day, hour, minute=0, zone="Europe/Copenhagen"):
    return datetime(2026, 12, day, hour, minute, tzinfo=ZoneInfo(zone)).timestamp()


TIME = "DTSTART:20261217T120000Z\nDTEND:20261217T130000Z\n"


class Times(unittest.TestCase):
    def test_outlook_zone_name_without_definition(self):
        m, = read("SUMMARY:A\nDTSTART;TZID=W. Europe Standard Time:20261217T130000\nDTEND;TZID=W. Europe Standard Time:20261217T140000")
        self.assertEqual((m["start"], m["end"]), (at(17, 13), at(17, 14)))

    def test_outlook_custom_zone(self):
        zone = ("BEGIN:VTIMEZONE\nTZID:Customized Time Zone\nBEGIN:STANDARD\nDTSTART:16010101T030000\nTZOFFSETFROM:+0200\nTZOFFSETTO:+0100\n"
                "RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=-1SU;BYMONTH=10\nEND:STANDARD\nBEGIN:DAYLIGHT\nDTSTART:16010101T020000\nTZOFFSETFROM:+0100\n"
                "TZOFFSETTO:+0200\nRRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=-1SU;BYMONTH=3\nEND:DAYLIGHT\nEND:VTIMEZONE\n")
        m, = read("SUMMARY:A\nDTSTART;TZID=Customized Time Zone:20261217T130000\nDTEND;TZID=Customized Time Zone:20261217T140000", head=zone)
        self.assertEqual(m["start"], at(17, 13))

    def test_no_zone_is_local(self):
        m, = read("SUMMARY:A\nDTSTART:20261217T130000\nDURATION:PT30M")
        self.assertEqual((m["start"], m["end"]), (datetime(2026, 12, 17, 13).timestamp(), datetime(2026, 12, 17, 13, 30).timestamp()))

    def test_weekly_keeps_clock_time_after_dst(self):
        found = read("SUMMARY:A\nDTSTART;TZID=Europe/Copenhagen:20260903T100000\nDTEND;TZID=Europe/Copenhagen:20260903T110000\nRRULE:FREQ=WEEKLY")
        self.assertEqual([m["start"] for m in found], [at(17, 10), at(24, 10)])

    def test_moved_and_deleted_occurrences(self):
        text = ("BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:t\n"
                "BEGIN:VEVENT\nUID:x\nDTSTAMP:20260101T000000Z\nSUMMARY:Daily\nDTSTART:20261215T090000Z\nDTEND:20261215T093000Z\n"
                "RRULE:FREQ=DAILY;COUNT=5\nEXDATE:20261218T090000Z\nEND:VEVENT\n"
                "BEGIN:VEVENT\nUID:x\nDTSTAMP:20260101T000000Z\nSUMMARY:Daily moved\nRECURRENCE-ID:20261217T090000Z\n"
                "DTSTART:20261217T150000Z\nDTEND:20261217T153000Z\nEND:VEVENT\nEND:VCALENDAR\n")
        found = sorted((m["start"], m["title"]) for m in feed.meetings(text.encode(), NOW))
        self.assertEqual(found, [(at(16, 10), "Daily"), (at(17, 16), "Daily moved"), (at(19, 10), "Daily")])

    def test_all_day(self):
        m, = read("SUMMARY:Holiday\nTRANSP:TRANSPARENT\nDTSTART;VALUE=DATE:20261217\nDTEND;VALUE=DATE:20261218")
        self.assertTrue(m["all_day"])
        self.assertEqual((m["start"], m["end"]), (datetime(2026, 12, 17).timestamp(), datetime(2026, 12, 18).timestamp()))


class Skipped(unittest.TestCase):
    def test_cancelled_free_and_declined(self):
        me = "X-WR-CALNAME:me@example.com\n"
        self.assertEqual(read(TIME + "SUMMARY:A\nSTATUS:CANCELLED", TIME + "SUMMARY:Canceled: A", TIME + "SUMMARY:Aflyst: A",
                              TIME + "SUMMARY:A\nTRANSP:TRANSPARENT", TIME + "SUMMARY:A\nX-MICROSOFT-CDO-BUSYSTATUS:FREE",
                              TIME + "SUMMARY:A\nATTENDEE;PARTSTAT=DECLINED:mailto:me@example.com", head=me), [])

    def test_someone_else_declined(self):
        self.assertEqual(len(read(TIME + "SUMMARY:A\nATTENDEE;PARTSTAT=DECLINED:mailto:you@example.com\nATTENDEE;PARTSTAT=ACCEPTED:mailto:me@example.com",
                                  head="X-WR-CALNAME:me@example.com\n")), 1)


class Places(unittest.TestCase):
    def place(self, lines):
        m, = read(TIME + "SUMMARY:A\n" + lines)
        return m["room"], m["service"], m["link"]

    def test_teams_in_text_and_room(self):
        link = "https://teams.microsoft.com/l/meetup-join/19%3ameeting_abc%40thread.v2/0?context=%7b%22Tid%22%3a%221%22%7d"
        self.assertEqual(self.place(f"LOCATION:1535-321\\; Microsoft Teams Meeting\nDESCRIPTION:Join<{link}>\\nBye"), ("1535-321", "Teams", link))

    def test_new_teams_link(self):
        self.assertEqual(self.place("LOCATION:Microsoft Teams-møde\nDESCRIPTION:https://teams.microsoft.com/meet/123?p=x"),
                         ("", "Teams", "https://teams.microsoft.com/meet/123?p=x"))

    def test_zoom_as_location(self):
        link = "https://aarhusuniversity.zoom.us/j/123456?pwd=abc"
        self.assertEqual(self.place("LOCATION:" + link), ("", "Zoom", link))

    def test_wrapped_by_outlook(self):
        wrapped = "https://eur01.safelinks.protection.outlook.com/?url=https%3A%2F%2Fau.zoom.us%2Fj%2F12%3Fpwd%3Dabc&data=05%7C02&reserved=0"
        self.assertEqual(self.place("DESCRIPTION:Here " + wrapped)[1:], ("Zoom", "https://au.zoom.us/j/12?pwd=abc"))

    def test_other_links_and_lookalikes_are_ignored(self):
        self.assertEqual(self.place("DESCRIPTION:https://meet.google.com/abc https://evilzoom.us/j/1 https://zoom.us.evil.com/j/1")[1:], (None, None))


class Links(unittest.TestCase):
    def kind(self, **open_):
        with mock.patch("urllib.request.urlopen", **open_):
            try:
                feed.download("https://example.com/a.ics")
            except (feed.Broken, feed.Offline) as e:
                return type(e)

    def test_kinds_of_failure(self):
        http = lambda code: feed.urllib.error.HTTPError("u", code, "x", {}, None)
        self.assertIs(self.kind(side_effect=http(404)), feed.Broken)
        self.assertIs(self.kind(side_effect=http(503)), feed.Offline)
        self.assertIs(self.kind(side_effect=feed.urllib.error.URLError("no network")), feed.Offline)
        page = mock.MagicMock()
        page.return_value.__enter__.return_value.read.return_value = b"<html>log in</html>"
        self.assertIs(self.kind(new=page), feed.Broken)

    def test_not_a_link(self):
        for link in ("hello", "file:///etc/passwd"):
            with self.assertRaises(feed.Broken):
                feed.download(link)


if __name__ == "__main__":
    unittest.main()
