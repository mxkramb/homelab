"""Tests for check_release_dates.py: python3 -I tools/test_check_release_dates.py"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_release_dates as crd  # noqa: E402

pending = json.dumps({"level": 20, "depName": "ghcr.io/x/y", "versions": ["1.1", "1.2"],
                      "msg": "Marking 2 release(s) as pending, as they do not have a releaseTimestamp and ..."})
error = json.dumps({"level": 50, "msg": "Repository has unknown error"})
fine = json.dumps({"level": 30, "msg": "Repository finished"})

missing, errors, finished = crd.findings([fine, pending, "not json", "[1]", error])
assert finished
assert missing == {"ghcr.io/x/y": ["1.1", "1.2"]}, missing
assert errors == ["Repository has unknown error"], errors

assert crd.main([fine]) == 0
assert crd.main([fine, pending]) == 1
assert crd.main([fine, error]) == 1
assert crd.main([]) == 1, "a run that never finished must not pass"
assert crd.main(["not json"]) == 1
print("check_release_dates: ok")
