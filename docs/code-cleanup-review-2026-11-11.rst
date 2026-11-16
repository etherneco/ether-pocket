Code cleanup and module review, 11 November 2026
================================================

Scope
-----

This review covers all 21 application/component directories named ``ether*``.
The initial inventory contained 349 Python, C++, header and QML source files, including
tests. All 159 Python files parsed successfully. Source review focused on
database access, repeated work during refresh, file/memory bounds, asynchronous
operations and existing tests. This is a targeted maintainability/performance
review, rather than proof that every hardware integration works.

Existing worktree changes were preserved. No packages were deployed, no phone
was contacted and no commits were created by this cleanup.

Changes in this pass
--------------------

EtherShell
~~~~~~~~~~

* Removed duplicate ``home`` functions in ``qml/Main.qml``. Qt rejected the
  component with ``Duplicate method name`` before the change. One function now
  accepts an optional destination and retains window activation and refresh.
* Extracted window, Wi-Fi and display parsing into ``src/statusparsing.h``.
  Regular expressions are constructed once, rather than for each output line.
* Window, network, display, telemetry, notification and unread-count signals
  are emitted only when their exposed values change, avoiding redundant QML
  updates. External commands remain asynchronous with their existing deadlines.
* Detect DPMS extension availability once per X connection. Polling no longer
  calls ``DPMSInfo`` repeatedly on servers without that extension. The supported
  hardware power policy and polling interval are unchanged.
* Added a QtTest target covering malformed command output, shell/sticky-window
  filtering, SSIDs containing colons, duplicate SSIDs and display connection
  parsing.

EtherAudio
~~~~~~~~~~

An unchanged refresh now requests one backend snapshot instead of three.
``Pulse.snapshot`` performs seven ``pactl`` calls, so this removes fourteen
subprocess launches per stable refresh. A new stream's configured volume and
focus-induced volume changes still trigger an effective-state readback.
Existing rollback and user-edited-volume behavior remain covered by tests.

EtherPhone
~~~~~~~~~~

Contacts and their telephone numbers are loaded with two queries for a normal
300-contact page, instead of one query plus one per contact. Unlimited exports
use batches of 500 IDs to respect SQLite parameter limits. Contact order,
number order, empty number lists, email decoding and search behavior are
preserved. A ``numbers(contact,number)`` index is created for existing as well
as new databases; EtherSMS can continue using the same shared schema.

EtherLock and EtherFingerprint
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Acceptance-file SHA-256 fingerprints are computed in 1 MiB chunks instead of
loading each complete executable into memory. Digest values and missing-file
failure behavior are unchanged. Fingerprint diagnostics read at most 256 bytes
from the compatibility file, matching the previous result without first reading
the complete file. Authentication policy, Argon2 parameters and biometric
acceptance gates are unchanged.

Module coverage
---------------

Numbers below are discovered Python tests, including the one optional dataset
skip under EtherLocation. Native builds/tests are listed separately.

.. list-table:: Review results by component
   :header-rows: 1
   :widths: 18 7 75

   * - Module
     - Tests
     - Review result
   * - EtherAudio
     - 25
     - Removed redundant snapshots; focus, route verification and rollback tests pass.
   * - EtherBackup
     - 35
     - Reviewed staging, integrity checks, chunked digests and retention; tests pass, including local SFTP fixtures.
   * - EtherBluetooth
     - native
     - Reviewed bounded retries and asynchronous audio commands; application builds and two policy suites pass.
   * - EtherCamera
     - 39
     - Reviewed bounded preview queues, capture ownership and document/library operations; tests pass.
   * - EtherCredentials
     - 10
     - Reviewed credential validation, throttling and Argon2 policy; tests pass, no cost reduction applied.
   * - EtherFiles
     - native
     - Reviewed worker pools, cancellation, result limits and traversal protection; application builds, all filesystem cases pass in a private unprivileged session.
   * - EtherFingerprint
     - 3
     - Bounded compatibility-file read; diagnostic and disabled-backend tests pass.
   * - EtherHardware
     - 21
     - Reviewed bounded event history, redaction and component refresh; tests pass.
   * - EtherLocation
     - 42
     - Reviewed map import bounds, provider/policy separation and current assisted-location changes; one optional overview dataset case skipped.
   * - EtherLock
     - 10
     - Streamed build fingerprints; policy, acceptance gates and event retention tests pass.
   * - EtherMAP
     - 30
     - Earlier indexed/limited track queries and streamed summaries remain covered; native application builds.
   * - EtherMobile
     - native
     - Reviewed D-Bus operations, bounded operation timers and data/usage sampling; application builds and cellular policy suite passes.
   * - EtherNotifications
     - 15
     - Earlier history index retained; reviewed retention, rate limits and privacy behavior; tests pass.
   * - EtherPhone
     - 23
     - Batched contact numbers; lifecycle, shared contacts, search and export-boundary tests pass.
   * - EtherPocket Control
     - 4
     - Reviewed bounded JPEG framing and single-frame display queue; transport tests pass. Real-device acceptance driver was not run.
   * - EtherPower
     - 21
     - Earlier streaming history aggregation retained; telemetry, policy and aggregation tests pass on Linux.
   * - EtherSensors
     - 27
     - Earlier reduced sysfs work retained; subscription, expiry and read-only fixture tests pass on Linux.
   * - EtherShare
     - host
     - Reviewed serialized NetworkManager calls and upstream/VPN checks; 18 host policy tests pass and native application builds.
   * - EtherShell
     - native
     - Full build, parser tests and startup checks pass for both classic and Experience interfaces.
   * - EtherSMS
     - native
     - Reviewed indexed message queries, transactions and subprocess handling; application builds and core suite passes.
   * - EtherUpdate
     - 42
     - Earlier single-query history and transition lookup retained; interruption, authorization and history tests pass.

Verification
------------

Verification used Debian 13 in the local ``EtherPocketBuild`` WSL environment,
Python 3.13.5 and Qt 6.8.2, with source snapshots on the Linux filesystem.
Separate Python processes avoid collisions between modules named ``core``.

* Component suites: 347 discovered tests, including one optional overview-map
  dataset skip. All other component cases pass.
* Host suites under ``tests/``: 83 passing tests, including sharing, modem data
  state, Bluetooth tooling, SMS models, storage, X11 and kernel audit fixtures.
* Combined Python result: 429 passing tests and one optional-data skip.
* Native Release builds: EtherShell, EtherFiles, EtherBluetooth, EtherMobile,
  EtherSMS, EtherMAP and EtherShare.
* Registered native suites: shell status parsing, two Bluetooth policy suites,
  cellular-state policy and SMS core tests pass.
* EtherFiles: all 16 QtTest entries pass, including setup/cleanup, with no
  failures/skips when run as an unprivileged user with a private home and D-Bus
  session. Running it as root without a session is unsuitable for Trash and
  permission acceptance.
* Classic and Experience shell startup checks both exit successfully after
  producing diagnostics and screenshots. Each used Xvfb, a private home, a
  private session bus and an unavailable system bus, so no host session or
  hardware services were used.
* ``git diff --check`` passes for the changed components.

Local logs, source inventory and startup artifacts are under the ignored
``build/review-*`` paths. No hardware call, modem, sensor, camera, power-button,
suspend or display-resume acceptance is implied by these checks.

Completed follow-up: speech playback and gallery
------------------------------------------------

EtherSMS now uses a separate ``ReadAloud`` component. Synthesis and playback
deliver stdin from ``QProcess::started`` callbacks; neither startup path calls
``waitForStarted``. Text remains bounded to 6,000 characters and synthesized
audio to 16,000,000 bytes. Duplicate requests are ignored while an utterance is
active. Stop requests clear pending data, kill the active helper and suppress
errors caused by intentional cancellation. A failed helper releases the busy
state so the user can retry. Closing the component kills its helpers and
defers process-object cleanup until exit, without waiting in the GUI thread.

Speech tests use temporary fake ``espeak-ng`` and ``paplay`` programs instead
of audio hardware. They cover payload/device arguments, event-loop progress,
duplicate requests, cancellation before startup and during both stages,
restart, missing/failing helpers, empty/oversized audio, text bounds and
component destruction.

EtherShell gallery enumeration, metadata reads and sorting now run in a
single-worker ``GalleryIndex``. A new refresh cancels older work and replaces
queued jobs. A generation check prevents an already queued stale result from
overwriting newer state. Results are published on the GUI thread in one update;
the last successful list stays available while scanning, on cancellation and
after a read error. The image viewer resets when that list actually changes.

The gallery retains at most 2,000 images with the newest modification times
among examined entries. It examines at most 100,000 filesystem entries per
scan, including directories. The bounded heap avoids collecting/sorting the
whole library. The interface shows loading, cancellation, read errors and an
explicit partial-library notice. These are display/traversal limits: no images
are deleted. Existing suffix matching, thumbnail decoding and screenshot-folder
classification are retained. Missing Pictures directories are created in the
worker. Cancellation is checked between entries; it cannot interrupt a kernel
filesystem call blocked on a slow or unavailable mount.

Gallery tests cover recursive ordering, screenshot-folder boundaries, bounded
newest-image selection, timestamp ties, traversal limits, cancellation, stale
queued results, GUI event-loop progress, error recovery and worker shutdown.

Follow-up verification on the same Linux/Qt environment:

* EtherSMS Release build and both CTest suites pass: ``ethersms-core`` and
  ``ethersms-readaloud`` (15 and 14 QtTest entries respectively).
* EtherShell Release build and both CTest suites pass: ``shell-status-parsing``
  and ``shell-gallery`` (6 and 10 QtTest entries respectively).
* These 45 passing QtTest entries include setup/cleanup; no cases are skipped.
* Classic and Experience shell startup checks pass again under isolated Xvfb.
* Local test logs: ``build/review-readaloud-tests.log`` and
  ``build/review-gallery-tests.log``. No phone, SMS recipient or real audio
  device was used.

Completed follow-up: X11 polling and phone acceptance
----------------------------------------------------

Software-blank polling is now once per second, with event-driven dispatch of
Xlib-buffered input before Qt sleeps. The native DPMS fallback retains its
previous frequency. On-device automated tests passed power/idle wake, long
press, volume steps/repeat and both screenshot-chord orders. The final build
is staged on the phone with the previous executables and launcher retained.
See ``ethershell-x11-polling-2026-11-11.rst`` for measurements, regression tests,
rollback and the baseline display-recovery incident. The user selected
automated testing; final-build physical-switch/panel acceptance remains open.

Follow-up on 2026-11-13: independent refresh backpressure
------------------------------------------------------

The old refresh guard was released when ``wmctrl`` finished, even if the
parallel ``nmcli`` and ``xrandr`` queries were still running. Repeated refresh
requests could therefore start overlapping slow helpers. Each query now has
its own in-flight guard, released on completion or startup failure through the
existing process completion callback. Window updates remain independent of
slow network/display queries. An unsuccessful query retains the previous
successful model instead of replacing it with empty or error-derived rows.
Polling intervals and display-power handling are unchanged by this follow-up.

``scripts/test-ethershell-refresh.py --binary /path/to/ethershell`` runs the
real native shell under a private Xvfb/session bus with temporary helper
executables and an unavailable system bus. It blocks network/display replies,
issues five refresh requests through the control socket and verifies that
window updates continue while only one network and display query is running.
It then releases the replies, makes all helpers fail and verifies that the
next refresh succeeds without overlapping instances. No live network rescan
or phone action is involved. The regression test passed, as did the three
existing CTest suites and Classic/Experience startup checks after the Release
rebuild. This follow-up is validated locally; it has not been deployed to the
phone.

EtherPocket Control showed the phone's gallery feed during the follow-up.
Clicks on a thumbnail and Home did not produce a confirmed navigation change,
so this observation is not recorded as successful remote-input acceptance.
