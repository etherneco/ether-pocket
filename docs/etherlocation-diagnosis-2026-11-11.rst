EtherPocket location diagnosis — 2026-11-11
=========================================

The connected GM1920 device was running kernel 4.14.117-perf. EtherLocation
was enabled, unlocked and idle, with no applications subscribed and no pending
permission requests. EtherMAP was in Follow Me mode with precise and background
tracking preferences enabled. No live or last-known fix was available.

Application failures and correction
-----------------------------------

EtherMAP caught StartUpdates permission failures in its general service-error
handler and displayed "EtherLocation unavailable". Its background preference
also made foreground subscriptions require a background grant unnecessarily.

The worker now preserves the service error, explains how to request and approve
permission, and distinguishes an outstanding GPS fix from permission failure.
Foreground subscriptions request foreground access; the explicit permission
request still includes the configured background preference. Background use
continues to require a separate background grant.

The updated /usr/share/ethermap/backend.py was installed with the previous file
saved as backend.py.before-location-20261111. EtherMAP was reopened. Through the
normal Maps and Location settings UI, a request was submitted and precise access
while using the application was granted. No background grant was added. On
returning to EtherMAP, the LOC indicator appeared and the application displayed
"Searching for a GPS fix". This verifies that foreground operation works despite
the enabled background preference and that the permission rejection is cleared.
Grants remain session-only and are lost when EtherLocation restarts.

Hardware result and remaining work
----------------------------------

A separate 90-second helper session ran as mobian using the installed native
provider, with diagnostic output and coordinates redacted. It received 90
in-progress position reports, zero successful fixes and zero satellite reports.
Stop was acknowledged and the client was released. Evidence is recorded in
evidence/etherlocation-probe-2026-11-11.json. Placement was not established;
absence of satellite reports does not establish a hardware or antenna defect.

The remaining failure is real GNSS acquisition. A clear-sky test is still needed;
no operational GPS claim, inferred position or online positioning fallback was
introduced. The existing online-positioning setting remains disabled.

Validation: all 25 EtherMAP tests passed, including regression cases for the
foreground/background grant distinction and actionable permission versus
acquisition messages. The updated worker was also exercised in the actual UI.
