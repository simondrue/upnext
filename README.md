# upnext

Your current and next meeting in the Mac menu bar.

upnext reads your calendars through ICS links (Outlook, Google, iCloud and others) and shows one pill: what you are in and how long is left, or what comes next and when. Click it to see where the meeting is, join it on Teams or Zoom, and see the rest of today and tomorrow.

| Icon | Meaning |
|---|---|
| grey clock | next meeting, later today |
| amber bell | starts within 15 minutes |
| red bell | starts within 5 minutes |
| grey speech bubble | in a meeting; the time is what is left |
| amber hourglass | the meeting ends within 5 minutes |
| grey moon | no more meetings today |
| red triangle | a calendar is not updating; open the menu to see why |

- `→ 12m` after the current meeting is the time until the next one. It shows only if that starts before, or within 30 minutes after, the current one ends.
- `+1` means that another meeting is running at the same time.

## Install

```sh
git clone <this repo> ~/git_repos/upnext
~/git_repos/upnext/install.sh
```

The installer sets up [SwiftBar](https://github.com/swiftbar/SwiftBar) and [uv](https://docs.astral.sh/uv/) with Homebrew if you don't have them, puts the plugin in SwiftBar's plugin folder, and starts SwiftBar at login. On an AU Mac, Heimdal blocks new software, so request elevation in Heimdal first.

Then click the pill → **Settings…** and paste your ICS links. If you move the folder, run `install.sh` again. To remove upnext, run `uninstall.sh`.

## Get your ICS link

**An ICS link works like a password:** anyone who has it can read your calendar. Don't share it or put it in a public place. upnext keeps it in `~/.config/upnext/`, which only your user can read.

### Outlook (work or school account)

This has to be done in Outlook on the web. The desktop app does not show the link.

1. Open [outlook.office.com/calendar](https://outlook.office.com/calendar) and log in.
2. Click the gear (**Settings**) at the top right.
3. Go to **Calendar** → **Shared calendars**.
4. Find **Publish a calendar**. (The section above it, *Share a calendar*, is for sharing with one person and gives no link.)
5. Under **Select a calendar**, choose your calendar, usually *Calendar*.
6. Under **Select permissions**, choose **Can view all details**. This matters:

   | Permission | What upnext can show |
   |---|---|
   | Can view when I'm busy | only that you are busy |
   | Can view titles and locations | titles and rooms, but **no Join button** |
   | **Can view all details** | titles, rooms and Teams/Zoom links |

7. Click **Publish**. Two links appear: HTML and ICS.
8. Click the **ICS** link → **Copy link**. It ends in `.ics`. The HTML link does not work in upnext.
9. Paste it in upnext's **Settings…**.

To change the permission later, choose the new one and publish again. If upnext then shows an error, or nothing changes, copy the ICS link again: it may be a new one. **Unpublish** turns the link off.

*No "Publish a calendar" section?* Your organisation may have turned it off; ask IT. The wording can also differ a little between versions of Outlook. See [Microsoft's guide](https://support.microsoft.com/en-us/office/share-your-calendar-in-outlook-com-7ecef8ae-139c-40d9-bae2-a23977ee58d5).

### Google Calendar

This has to be done on a computer; the phone app does not show the link.

1. Open [calendar.google.com](https://calendar.google.com).
2. Click the gear → **Settings**.
3. On the left, under **Settings for my calendars**, click the calendar.
4. Scroll down to **Integrate calendar**.
5. Copy **Secret address in iCal format**. (The *Public address* only works if the whole calendar is public.)
6. Paste it in upnext's **Settings…**.

If the link gets out, click **Reset** next to it to make a new one. If there is no secret address, your organisation may have turned it off. See [Google's guide](https://support.google.com/calendar/answer/37648).

### iCloud

In the Calendar app or on [icloud.com/calendar](https://www.icloud.com/calendar), turn on **Public Calendar** in the calendar's sharing settings and copy the link. It starts with `webcal://`, which works as it is. Anyone who has the link can see that calendar.

## Use

Click the pill:

- The line at the top is today; the red mark is now.
- Click a **location** to copy it, or **Join** to open Teams or Zoom.
- The dot shows which calendar a meeting is from.
- **Refresh** reads the calendars now. Otherwise it happens every 15 minutes.

**Settings…** has the calendars (name, link and colour), how often to update, when the icon turns amber and red, the pill's maximum width, and words to hide: `lunch, focus` hides every meeting with one of those in the title. Saving checks that each link works.

upnext leaves out meetings that are cancelled or marked as free. Declined ones are left out when the calendar says so, which Google's main calendar does; Outlook's link may not. All-day events show only in the menu, not in the pill.

## Troubleshooting

- **A change in my calendar doesn't show.** The calendar's own server decides how soon a change gets into the ICS link, so it can take longer than upnext's 15 minutes. **Refresh** can't speed that up.
- **No Join button.** Only Teams and Zoom links in the invite are used. In Outlook, check that the calendar is published with *Can view all details*.
- **Red triangle.** The menu says which calendar and why. A refused link shows at once; being offline shows after an hour, and the last meetings stay in the menu until then and after.
- **The pill is missing.** macOS hides menu bar items that don't fit, for example beside the notch. Set a smaller maximum width, or quit another menu bar app.
- In a terminal, `./upnext fetch` reads the calendars and prints any errors.

## How it works

| Piece | What it does |
|---|---|
| `upnext`, `upnext.py` | The menu, settings and actions. SwiftBar runs `upnext menu` every minute. |
| `lib/feed.py` | Reads an ICS link and expands repeating meetings. |
| `lib/pick.py` | Decides what the pill shows. |
| `lib/draw.js` | Draws the pill and the other images. |
| `lib/form.js` | The settings window. |
| `~/.config/upnext/` | Your settings, and the meetings from the last update. |

The menu is drawn from the saved meetings, so it never waits for the network. When they are too old, `upnext menu` starts `upnext fetch` in the background.

Run the tests with `.venv/bin/python -m unittest discover tests`.
