EtherShell X11 polling and device acceptance, 11 November 2026
============================================================

Change
------

The GM1920 uses the commissioned ``ETHERSHELL_SOFT_BLANK=1`` workaround.
XScreenSaver notifications now update the cached display state immediately.
A one-second watchdog replaces the previous 100 ms polling interval in this
mode when the XScreenSaver extension is available. Native DPMS and servers
without that extension retain the previous 100 ms interval.

``X11EventPump`` watches both the X socket and Qt's ``aboutToBlock`` signal.
The latter drains events already buffered by synchronous Xlib replies before
Qt sleeps. Testing the local Xlib queue does not send an X request. Consequently
side-key dispatch no longer depends on a high-frequency display-status timer.
The event pump is disconnected before its X display is closed.

The ``screenBlank`` QML property reads the cached state instead of performing
another X round trip. Explicit blank/wake operations still query the server
after the request. Queries use stack-allocated XScreenSaver information.
The black cover is synchronized on state transitions and periodically while
blanked, rather than repeatedly unmapped while already awake.

The existing 500 ms wake-press guard, 1.5 s long-press threshold, screenshot
chord handling, volume repeat cadence, lock gate and external-display policy
are retained. Read-only ``power-display`` diagnostics expose the watchdog
interval/query count, pending audio work and power-menu visibility for tests.

Device validation also exposed saved ``favorites: null`` in the existing
configuration. Favorites are normalized to a string list when loading, so
QML no longer calls ``indexOf`` on null. Isolated startup checks include that
saved configuration case.

Device procedure and recovery incident
--------------------------------------

Tests used the existing unlocked session on the OnePlus 7 Pro 5G GM1920,
disk identity ``GM1920-548cb338-mobian-sda21``, over authenticated USB SSH.
The user requested automated tests only; no physical switch or physical-panel
acceptance is claimed for the final build.

During the initial baseline attempt, while the previous
``2.1.0-readable-data-e43c6e41b218`` executable was still running, the user
reported a black/unresponsive display. Shell wake/saver-reset commands reported
On but did not restore the physical panel. The documented recovery was applied:
cycle DSI-1 back to the same ``1440x3120x60x187200`` mode, request DPMS On,
disable DPMS again and reapply brightness 300. The user explicitly confirmed
that both image and touch returned. The new polling executable had not been
started at the time of this incident. The initial DPMS state was not recorded,
and these combined recovery actions do not isolate a kernel/driver cause.

The acceptance script was then hardened to require DPMS disabled and an
external software saver (kind 2) before blanking. It checks that the latest
``dsi_panel_disable`` kernel-log marker remains unchanged during the run.
``actual_brightness == 0`` is not used as panel-on/off evidence; the existing
device report documents that this value is unreliable for visible output.

A guarded baseline run completed successfully. Builds were staged beside the
previous executable and switched using the existing current-session launcher.
Each deployment had a ten-minute rollback timer. The final timer was cancelled
only after acceptance for that exact staged executable succeeded. XFCE, Xorg,
applications, modem, kernel and hardware services were not restarted by the
shell deployment. The DSI recovery above was a separate recovery operation.

Results
-------

Final executable:
``/opt/ethershell2/2.1.0-x11-polling-d50610656835/usr/bin/ethershell``.

SHA-256:
``d506106568350793b6d7e4fd3e4ab01689422217393606dc89a757a4d5ce6b92``.

The final on-device automated run passed:

* Three short-power blank/wake cycles, with wake still retained after release.
* Idle blanking using a temporary two-second timeout, followed by power wake.
* A long Power hold opens the Power menu; Escape closes it without blanking.
* Volume down/up produces exactly one five-point step; holding volume repeats.
* Both Power-first and Volume-Down-first screenshot chords produce exactly one
  PNG and preserve volume/display state.
* DPMS stays disabled, the external saver remains registered and no new
  ``dsi_panel_disable`` marker appears.

Volume-repeat changes are asynchronous through EtherAudio. The test waits for
both pending shell volume steps and the current audio request to finish before
establishing an independent screenshot-chord baseline. This avoids mistaking a
late repeat step for a screenshot-chord side effect.

Original per-channel volume values, screen-saver settings and the prior route
were restored. The display was left awake. Only screenshots created by each
test were removed; existing library contents were retained.

In the final ten-second idle observation there were exactly ten display-status
queries, matching the new one-second interval. The scheduled watchdog is thus
ten times less frequent in the phone's software-blank configuration. Main-thread
voluntary context switches were 709 in the guarded baseline observation and
370 in the final observation. CPU ticks were 130 and 155 respectively. These
short, uncontrolled samples do not establish CPU or battery savings; the
confirmed reduction is in watchdog frequency and X11 status queries.

Native validation used Qt 6.8.2 under WSL. All three CTest suites passed under
Xvfb: status parsing, gallery and X11 event pumping. The event-pump regression
cases cover pre-buffered events, events read while awaiting a synchronous X
reply, socket-delivered events and disconnecting the dispatcher on destruction.
Classic and Experience startup checks passed with a persisted null-favorites
fixture. Both native and ARM64 Release executables built successfully.

Local evidence and rollback
---------------------------

* ``evidence/ethershell-x11-polling-baseline.json``
* ``evidence/ethershell-x11-polling-optimized.json``
* ``evidence/ethershell-x11-polling-deployment.json`` and the archived initial
  deployment receipt.
* ``scripts/test-ethershell-x11-polling.py`` reproduces the opt-in automated
  acceptance. It refuses active audio playback/recording and a locked session.
* ``scripts/deploy-ethershell-polling.py rollback`` restores the previous staged
  build and its launcher. Its receipt identifies the saved rollback script.
  The initial staged receipt retains a second rollback path to the original
  pre-review build.

The earlier physical-panel recurrence remains a separate kernel/display
limitation. Passing X11 state, framebuffer or remote-control checks is not proof
that the physical switches and panel work in every power state.
