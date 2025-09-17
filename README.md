# Week Number (Badge + Weeks Popup)

Shows the current week number on the Chrome toolbar badge. Clicking the icon opens a popup
listing past and future week numbers with start/end dates. Supports ISO (Mon–Sun) and US (Sun–Sat) rules.

## Features
- Badge shows current week number.
- Popup shows −10…+10 weeks around today, with dates.
- Mode toggle: ISO vs US (saved in sync storage).
- No ads, tracking, or external network calls.

## Permissions
- `storage`: save your selected week-number mode (ISO/US).
- `alarms`: refresh the badge text periodically.

## Build
Manifest V3, background service worker (classic). No remote code execution.

## License
MIT
