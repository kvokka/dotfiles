#!/usr/bin/env zsh

set -eufo pipefail

trap 'killall Dock' EXIT

declare -a remove_labels=(
	Launchpad
	Messages
	Mail
	Maps
	Photos
	FaceTime
	Calendar
	Contacts
	Reminders
	Notes
	Freeform
	TV
	Music
	Keynote
	Numbers
	Pages
	"App Store"
	"Visual Studio Code"
)

for label in "${remove_labels[@]}"; do
	dockutil --no-restart --remove "${label}" || true
done

dockutil --no-restart --add /Applications/Google\ Chrome.app --position 1 &>/dev/null || true

dockutil --add /Applications/Ghostty.app/ --position 2 &>/dev/null || true
