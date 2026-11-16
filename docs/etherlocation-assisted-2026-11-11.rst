Assisted location on EtherPocket — 2026-11-11
============================================

The user requested working indoor location and GPS assistance comparable to
Android. This explicitly enabled online positioning on the connected GM1920.
Android partitions and modem firmware were only read, never modified.

Findings
--------

The original Android vendor gps.conf specifies supl.google.com:7275, SUPL mode
3, NTP and XTRA. izat.conf enables xtra-daemon and delegates network positioning
to com.google.android.gms. Debian had no GeoClue deployment, no orbit/time
delivery, and the effective LOC mode was standalone.

The modem reports its own HTTPS sources for xtra3Mgrcej.bin at path1, path2 and
path3.xtracloud.net. It initially rejected UTC time and XTRA injection with LOC
GENERAL_FAILURE. After setting the engine lock to QMI_LOC_LOCK_TYPE_NONE, both
were accepted. The previous lock state could not be read (Get Engine Lock
returned no lock field), so a previously locked state is not asserted as fact.
The lock enum's NONE value is 1, not 0.

The modem accepted all 49 parts of the 49,660-byte real XTRA file and reported
168 hours of assistance validity. An additional 180-second indoor satellite
attempt still produced no successful satellite fix. GPS acquisition is therefore
not verified; accepting assistance does not prove reception or a fix.

Live network requests found no Wi-Fi match, but a real serving LTE identity
(PLMN, tracking area and global cell ID) returned a beaconDB location. This is
a network estimate, not satellite GPS. A conservative 1 km minimum uncertainty
is applied to cellular estimates even if the server reports a smaller radius.
IP fallback is explicitly disabled. Wi-Fi entries with locally administered
addresses, empty SSIDs or _nomap/_optout suffixes are excluded.

Implementation and configuration
--------------------------------

GPS preparation now runs only when an authorised app or bounded test creates
positioning demand. It unlocks the engine, supplies UTC with a conservative
60-second uncertainty, and, when online positioning is authorised, downloads
and injects modem-selected XTRA. HTTPS hosts and the orbit filename are
allowlisted; redirects are refused; downloads are size-bounded and privately
cached for at most 24 hours. The preparation process replaces itself with the
existing native GNSS helper, preserving service supervision and stop behavior.

The optional beaconDB network provider runs alongside GNSS when networkBackend
is beacondb and networkAuthorized is true. It performs fresh Wi-Fi scans, then
uses the real serving LTE identity if Wi-Fi has no match. It never uploads
history, submits database measurements, or substitutes an IP exit location.
Requests stop with positioning demand; a late response cannot republish after
stop or consent removal. Existing app permission, lock and precision checks
also apply to network positions.

Wi-Fi queries run in nmcli subprocesses rather than opening/closing D-Bus
connections in the service's worker thread. The initial worker implementation
was followed by a service exit and discarded. A narrow Polkit rule permits the
device owner mobian to scan Wi-Fi even when the deployment session is outside
logind's active seat. Existing Wi-Fi radio control remains available.

GeoClue is also installed and configured for beaconDB query-only use, but the
selected provider is the direct Wi-Fi/LTE adapter because the working cellular
path uses direct QMI rather than a connected ModemManager bearer. The existing
GeoClue adapter now requests exact-level data so that Wi-Fi sources can be used,
instead of requesting city-level accuracy.

The Python app client follows D-Bus name-owner changes after service restarts.
Permissions remain session-only, as before. EtherMAP automatically uses its
already-authorised online tile layer when an auto-selected offline region does
not cover the actual device position. An explicitly selected offline region
is preserved. This fixes the blank Westminster-only map outside that dataset.

Deployment is reproducible with scripts/deploy-etherlocation-assisted.py after
building the two ARM64 executables. It saves the previous files and settings in
/var/backups/etherlocation-assisted-20261111. The live shell's compiled Location
settings layout is not replaced; updated integration QML is staged for its next
normal build. Current online consent/configuration was applied for this request.

Validation and boundaries
-------------------------

42 EtherLocation and 25 EtherMAP tests pass on the Debian build host, including
the full D-Bus/GLib tests. Both ARM64 targets build. Regression tests cover LTE
identity validation, privacy opt-outs, nmcli escaping, cellular uncertainty,
request cancellation, redirect rejection, and XTRA URL restrictions.

Live installation hashes and backups are recorded in
evidence/etherlocation-assisted-install-2026-11-11.json. The satellite attempt
is recorded in evidence/etherlocation-assisted-probe-2026-11-11.json. No precise
coordinates, AP identifiers or cellular identities are included in these files.

Final device acceptance: EtherMAP displays a blue live cellular position and
its 1 km uncertainty circle over actual OSM street tiles inside the room.
The provider status is Fix acquired, live=true, provider=cellular. XTRA/time
acceptance is exposed in the service state. Satellite visibility subsequently
rose to 31 reported satellites, without a verified satellite fix.

The service stayed running through repeated updates and reopening EtherMAP.
A real Stop/Follow cycle changed active/live from true/true to false/false and
back to true/true, with fresh network timestamps and the same service PID.
Redacted evidence: evidence/etherlocation-assisted-lifecycle-2026-11-11.json and
evidence/etherlocation-assisted-live-2026-11-11.json. The map screenshot is
evidence/etherlocation-indoor-map-2026-11-11.png.

Google Play Services and a complete SUPL socket bridge are not installed or
claimed. Indoor network positioning and assistance delivery can be verified
independently of outdoor satellite accuracy and acquisition timing.

Protocol and provider references:

* https://github.com/linux-mobile-broadband/libqmi/blob/main/data/qmi-service-loc.json
* https://github.com/linux-mobile-broadband/libqmi/blob/main/src/libqmi-glib/qmi-enums-loc.h
* https://beacondb.net/
* https://beacondb.net/privacy/
