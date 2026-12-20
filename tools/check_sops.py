#!/usr/bin/env python3
"""Checks that sensitive data in the repo is only stored post-quantum encrypted.

Rules (reasoning: docs/requirements.md, section 8):
1. Files `*.sops.yaml`, `*.sops.yml`, `*.sops.json`:
   - have SOPS metadata,
   - use only age recipients `age1pq1…` with the stanza `mlkem768x25519`
     (no classic X25519 recipients, no PGP, no cloud KMS),
   - contain no unencrypted values (allowed: keys with `unencrypted_suffix`
     and, with `encrypted_regex`, fields outside of it).
2. All other YAML files: no Kubernetes `Secret` with `data` or `stringData`.

Usage: check_sops.py FILE... (as pre-commit calls it). Exit code 1 on errors.
"""

import base64
import json
import os
import re
import sys

import yaml

PQ_PREFIX = "age1pq1"
PQ_STANZA = "mlkem768x25519"
OTHER_KEY_TYPES = ("pgp", "kms", "gcp_kms", "azure_kv", "hc_vault")
UNSUPPORTED = ("unencrypted_regex", "encrypted_suffix", "encrypted_comment_regex", "unencrypted_comment_regex")
SOPS_SUFFIX = re.compile(r"\.sops\.(ya?ml|json)$")


def is_sops_file(path):
    # `.sops.yaml` itself is the SOPS configuration, not an encrypted file
    return bool(SOPS_SUFFIX.search(path)) and os.path.basename(path) != ".sops.yaml"


def load(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.endswith(".json"):
        return [json.loads(text)]
    return [d for d in yaml.safe_load_all(text) if d is not None]


def stanzas(enc):
    """Returns the stanza types from an ASCII-armored age header."""
    lines = [line.strip() for line in enc.strip().splitlines() if line.strip() and not line.startswith("-----")]
    raw = base64.b64decode("".join(lines))
    return [line.split(b" ")[1].decode() for line in raw.split(b"\n") if line.startswith(b"-> ")]


def check_metadata(meta):
    errors = []
    for key_type in OTHER_KEY_TYPES:
        if meta.get(key_type):
            errors.append(f"key type {key_type} is not allowed, only age with post-quantum")
    for option in UNSUPPORTED:
        if meta.get(option):
            errors.append(f"SOPS option {option} is not supported, only encrypted_regex")
    recipients = meta.get("age") or []
    if not recipients:
        errors.append("no age recipient")
    for entry in recipients:
        r = entry.get("recipient", "")
        if not r.startswith(PQ_PREFIX):
            errors.append(f"recipient {r[:16]}… is not post-quantum ({PQ_PREFIX}…)")
        try:
            types = stanzas(entry.get("enc", ""))
        except (ValueError, IndexError):
            types = []
        if types != [PQ_STANZA]:
            errors.append(f"stanza {types} is not post-quantum ({PQ_STANZA})")
    return errors


def unencrypted(node, path, required, regex, suffix):
    """Yields paths of plaintext values that should be encrypted."""
    if isinstance(node, dict):
        for k, v in node.items():
            k = str(k)
            if suffix and k.endswith(suffix):
                continue
            below = required or (regex is not None and re.search(regex, k) is not None)
            yield from unencrypted(v, path + [k], below, regex, suffix)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from unencrypted(v, path + [str(i)], required, regex, suffix)
    elif required and not (isinstance(node, str) and node.startswith("ENC[")):
        yield ".".join(path)


def check_sops(path):
    try:
        docs = load(path)
    except (yaml.YAMLError, json.JSONDecodeError) as e:
        return [f"not readable: {e}"]
    if len(docs) != 1 or not isinstance(docs[0], dict) or "sops" not in docs[0]:
        return ["no SOPS metadata, file is not encrypted"]
    data = dict(docs[0])
    meta = data.pop("sops") or {}
    errors = check_metadata(meta)
    regex = meta.get("encrypted_regex")
    suffix = meta.get("unencrypted_suffix")
    for p in unencrypted(data, [], regex is None, regex, suffix):
        errors.append(f"value {p} is not encrypted")
    return errors


def check_yaml(path):
    try:
        docs = load(path)
    except yaml.YAMLError:
        return []  # e.g. a Helm template; yamllint checks the syntax
    errors = []
    for d in docs:
        if isinstance(d, dict) and d.get("kind") == "Secret" and (d.get("data") or d.get("stringData")):
            errors.append("plaintext Kubernetes Secret; belongs in a *.sops.yaml")
    return errors


def check_file(path):
    if is_sops_file(path):
        return check_sops(path)
    if path.endswith((".yaml", ".yml")):
        return check_yaml(path)
    return []


def main(argv):
    status = 0
    for path in argv:
        for error in check_file(path):
            print(f"{path}: {error}")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
