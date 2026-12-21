"""Fail when Renovate cannot see a release date for a dependency, or logs an error.

The 3-day wait (ADR 0004) needs a release date. Registries without one (seen: the
AWS mirror, GHCR, Quay) leave updates pending forever, silently. CI runs Renovate in
lookup mode on this repository and pipes its JSON log here; a dependency without dates
then shows as a red check instead of a dependency that never updates.

Fix for a new finding, in renovate.json5: look the image up where dates exist
(overridePackageName, same digest), or accept it with
minimumReleaseAgeBehaviour: 'timestamp-optional' and a reason.

Usage: renovate ... | python3 -I tools/check_release_dates.py   (LOG_FORMAT=json)
"""

import json
import sys

NO_DATE = "do not have a releaseTimestamp"
ERROR = 50  # bunyan level of Renovate's ERROR


FINISHED = "Repository finished"


def findings(lines):
    missing, errors, finished = {}, [], False
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        if entry.get("msg") == FINISHED:
            finished = True
        if NO_DATE in entry.get("msg", ""):
            missing[entry.get("depName", "?")] = entry.get("versions", [])
        elif entry.get("level", 0) >= ERROR:
            errors.append(entry.get("msg", ""))
    return missing, errors, finished


def main(stream):
    missing, errors, finished = findings(stream)
    if not finished:
        print("Renovate did not finish the repository: no result to check")
        return 1
    for dep, versions in sorted(missing.items()):
        print(f"no release date: {dep} ({len(versions)} release(s) would wait forever)")
    for msg in errors:
        print(f"Renovate error: {msg}")
    if not missing and not errors:
        print("every dependency has release dates, no Renovate errors")
    return 1 if missing or errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.stdin))
