#!/bin/bash
# Sets up upnext: SwiftBar, Python, the menu bar plugin and your calendars.
# Safe to run again.
set -eu

HERE="$(cd "$(dirname "$0")" && pwd -P)"
PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"

need_brew() {
    command -v brew > /dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
}

# SwiftBar, in ~/Applications so no admin password is needed
swiftbar=/Applications/SwiftBar.app
[ -d "$swiftbar" ] || swiftbar="$HOME/Applications/SwiftBar.app"
if [ ! -d "$swiftbar" ]; then
    need_brew
    mkdir -p "$HOME/Applications"
    brew install --cask --appdir="$HOME/Applications" swiftbar
fi

# Python and the calendar libraries, in .venv
command -v uv > /dev/null || { need_brew; brew install uv; }
(cd "$HERE" && uv sync --managed-python)

# Menu bar plugin, in SwiftBar's plugin folder (set to ~/SwiftBar if SwiftBar has none yet)
plugins=$(defaults read com.ameba.SwiftBar PluginDirectory 2> /dev/null) || {
    plugins="$HOME/SwiftBar"
    defaults write com.ameba.SwiftBar PluginDirectory -string "$plugins"
}
plugins="${plugins/#\~/$HOME}"
mkdir -p "$plugins"
cat > "$plugins/upnext.1m.sh" <<EOF
#!/bin/bash
# <xbar.title>upnext</xbar.title>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideSwiftBar>true</swiftbar.hideSwiftBar>
exec "$HERE/upnext" menu
EOF
chmod +x "$plugins/upnext.1m.sh"
echo "Menu bar plugin written to $plugins/upnext.1m.sh"

# Start SwiftBar now and at every login
osascript -e 'on run argv' -e 'tell application "System Events" to if not (exists login item "SwiftBar") then make login item at end with properties {path:(item 1 of argv), hidden:true}' -e 'end run' "$swiftbar" > /dev/null \
    || echo "Could not add SwiftBar to login items; turn on 'Launch at login' in SwiftBar's preferences."
open "$swiftbar"

if [ -f "$HOME/.config/upnext/settings.json" ]; then
    echo "Done."
else
    echo "Done. Click 'Add a calendar' in the menu bar and choose 'Settings…'."
fi
