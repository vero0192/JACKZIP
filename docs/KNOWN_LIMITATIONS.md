# Known boundaries and unverified gates

- Real iPhone Safari, Android hardware, desktop Safari, Add to Home Screen, virtual-keyboard behavior, and installed standalone safe areas require device verification. Chromium emulation is not a real-device pass.
- Historical Firefox executor failure was superseded by local loopback smoke evidence across Chromium, Firefox and WebKit at the audited checkpoint; the current revision and physical devices still require acceptance.
- Live provider responses were spot-checked. Provider coverage, rate limits, uptime, and accuracy across all ZIPs are not guaranteed.
- The ACS dataset is not bundled for offline enrichment. The cached shell may load offline, but the protected workspace is locked while access cannot be verified. No offline enrichment is promised.
- ZIP-to-ZCTA resolution uses an exact same-number match in the pinned Census release. A full versioned crosswalk is not bundled. Missing ZCTAs remain unresolved.
- MAP is a coordinate plot of supplemental postal representative points. It does not render ZIP/ZCTA polygons, routing, building heights, or a 3D city.
- Direct files are TXT/CSV only, up to 5 MB. OCR/PDF-extracted text can be pasted; PDF/XLSX/image/OCR file decoding is not implemented.
- Ambiguous tokens and conflicting context require review. UI review lists show their documented first 150/200 entries; raw input and complete canonical records remain in memory. Canonical unranked records are included in the default filtered-plus-unranked and all-canonical export scopes; visible ranked scope excludes them. Parser-only review tokens are not exported.
- ADMIN, VIP and GUEST are server-authorized roles in the protected candidate. Managed identity, credential rotation and production acceptance are not yet certified.
- ZIP values are quoted strings in CSV bytes. Spreadsheet software may still infer numbers on import; import the ZIP column as text to preserve leading zeros.
- Multiline quoted input needs a recognizable header with an explicit ZIP or postal-code column.
