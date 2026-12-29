# Pinned Pacific timezone data

The guest uses the **America/Los_Angeles** zone from public-domain IANA tzdata 2026c. The exact original data archive and its LICENSE are retained here, with SHA-256 pins in PIN.json. The selected TZif file is installed in the guest at /usr/share/zoneinfo/America/Los_Angeles; the build-time calendar uses the same pinned zone, so daylight-saving transitions and midnight boundaries do not depend on the build host's timezone database.

To regenerate the single file with the recorded zic version:

```sh
mkdir -p zone-build
tar -xOf tzdata2026c.tar.gz northamerica > zone-build/northamerica
zic -b slim -d zone-build/compiled zone-build/northamerica
cmp zone-build/compiled/America/Los_Angeles America/Los_Angeles
```

The bundled `zoneinfo.tar.gz` contains 597 slim timezone files and aliases (regular TZif files, no links), deterministically compiled from the same archive using the eight regional source files plus etcetera and backward. At guest boot, the browser worker supplies its local IANA zone and a numeric UTC-offset fallback. These values never leave the local browser, and the clock uses the guest timezone without changing the explicit Pacific calendar. No private calendars or network services are required.
