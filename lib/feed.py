"""Reads ICS links: download, then turn one calendar into a flat list of meetings."""
import hashlib
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import unquote

import icalendar
import recurring_ical_events

# Meetings kept per calendar, so the menu still works after some days offline.
DAYS_BACK, DAYS_AHEAD = 1, 7

JOIN_LINKS = {
    "Teams": re.compile(r"https://teams\.(?:microsoft|live)\.com/(?:l/meetup-join|meet)/[^\s<>\"')\]]+", re.I),
    "Zoom": re.compile(r"https://(?:[a-z0-9-]+\.)*zoom\.(?:us|com)/(?:j|my|s|w|wc)/[^\s<>\"')\]]+", re.I),
}
# Locations that only say that the meeting is online.
ONLINE = re.compile(r"(microsoft )?teams([ -]?(meeting|møde))?|zoom([ -]?(meeting|møde))?|https?://\S+", re.I)
CANCELLED = re.compile(r"(cancell?ed|aflyst):", re.I)


class Broken(Exception):
    """The link itself is wrong: refused by the server, or not a calendar."""


class Offline(Exception):
    """Could not get an answer now; the link may be fine."""


def download(link):
    link = re.sub(r"^webcals?://", "https://", link.strip(), flags=re.I)
    if not re.match(r"https?://", link, re.I):
        raise Broken("not a web link")
    try:
        request = urllib.request.Request(link, headers={"User-Agent": "upnext"})
        with urllib.request.urlopen(request, timeout=20) as answer:
            data = answer.read()
    except urllib.error.HTTPError as e:
        # 408, 429 and 5xx are the server having trouble, not a bad link.
        kind = Offline if e.code in (408, 429) or e.code >= 500 else Broken
        raise kind(f"server says {e.code} {e.reason}") from None
    except ValueError:
        raise Broken("not a web link") from None
    except OSError as e:
        raise Offline(str(getattr(e, "reason", e))) from None
    if b"BEGIN:VCALENDAR" not in data[:2000]:
        raise Broken("the link does not lead to an ICS calendar")
    return data


def join_link(component):
    """The first Teams or Zoom link in the invite, as (service, link)."""
    names = ("X-MICROSOFT-SKYPETEAMSMEETINGURL", "X-GOOGLE-CONFERENCE", "URL", "LOCATION", "DESCRIPTION", "X-ALT-DESC")
    text = "\n".join(str(component.get(name, "")) for name in names).replace("&amp;", "&")
    # Outlook can wrap links: https://eur01.safelinks.protection.outlook.com/?url=<encoded link>&data=...
    unwrapped = re.sub(r"https://[\w.-]+\.safelinks\.protection\.outlook\.com/\S*?[?&]url=([^&\s>]+)[^\s>]*",
                       lambda m: unquote(m[1]), text)
    for service, pattern in JOIN_LINKS.items():
        if found := pattern.search(unwrapped):
            return service, found[0]
    return None, None


def room(location):
    parts = [" ".join(p.split()) for p in re.split(r"[;\n]", location)]
    return "; ".join(p for p in parts if p and not ONLINE.fullmatch(p))


def skipped(component, owner):
    if str(component.get("STATUS", "")).upper() == "CANCELLED" or CANCELLED.match(str(component.get("SUMMARY", ""))):
        return True
    attendees = component.get("ATTENDEE", [])
    for person in attendees if isinstance(attendees, list) else [attendees]:
        # Google names the main calendar after its owner's address.
        if owner and str(person).lower() == f"mailto:{owner}" and person.params.get("PARTSTAT") == "DECLINED":
            return True
    return False


def meetings(data, now=None):
    """Meetings around now (a naive local time), repeats expanded."""
    now = now or datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        calendar = icalendar.Calendar.from_ical(data)
        owner = str(calendar.get("X-WR-CALNAME", "")).lower()
        found = recurring_ical_events.of(calendar, skip_bad_series=True).between(
            (midnight - timedelta(days=DAYS_BACK)).astimezone(), (midnight + timedelta(days=DAYS_AHEAD + 1)).astimezone())
    except Exception as e:
        raise Broken(f"could not read the calendar: {e}") from e
    result = []
    for c in found:
        if skipped(c, owner):
            continue
        start, end = c.start, c.end
        all_day = not isinstance(start, datetime)
        free = str(c.get("TRANSP", "")).upper() == "TRANSPARENT" or str(c.get("X-MICROSOFT-CDO-BUSYSTATUS", "")).upper() == "FREE"
        if free and not all_day:  # all-day events are marked free by default
            continue
        if all_day:
            start, end = (datetime(d.year, d.month, d.day) for d in (start, end))
        title = " ".join(str(c.get("SUMMARY", "")).split()) or "Untitled"
        # Times without a time zone are taken as local.
        start, end = start.timestamp(), end.timestamp()
        service, link = join_link(c)
        result.append({
            "id": hashlib.sha256(f"{title.lower()}|{start}|{end}".encode()).hexdigest()[:16],
            "title": title, "start": start, "end": end, "all_day": all_day,
            "room": room(str(c.get("LOCATION", ""))), "service": service, "link": link,
        })
    return result
