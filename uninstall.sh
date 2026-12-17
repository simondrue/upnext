#!/bin/bash
# Removes upnext: the menu bar plugin and ~/.config/upnext, with your links and settings.
# SwiftBar and this folder are left alone.
set -eu

plugins=$(defaults read com.ameba.SwiftBar PluginDirectory 2> /dev/null) || plugins="$HOME/SwiftBar"
rm -f "${plugins/#\~/$HOME}/upnext.1m.sh"
rm -rf "$HOME/.config/upnext"

echo "Done. SwiftBar is still installed; to remove it: brew uninstall --cask swiftbar, and remove it from Login Items."
