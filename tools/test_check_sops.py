"""Tests for check_sops.py. Usage: python3 -I tools/test_check_sops.py

The fixtures in tools/fixtures/ were generated with sops 3.13.3 and age 1.4.0
using throwaway keys (post-quantum, and classic X25519 via `age-keygen -pq=false`).
The private keys were deleted right away; the content is a test value.
"""

import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import check_sops  # noqa: E402

FIX = os.path.join(HERE, "fixtures")


def write(content, name):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


class SopsFiles(unittest.TestCase):
    def test_pq_with_encrypted_regex_passes(self):
        self.assertEqual(check_sops.check_file(os.path.join(FIX, "pq.sops.yaml")), [])

    def test_pq_fully_encrypted_passes(self):
        self.assertEqual(check_sops.check_file(os.path.join(FIX, "pq-full.sops.yaml")), [])

    def test_classic_recipient_is_rejected(self):
        errors = check_sops.check_file(os.path.join(FIX, "legacy.sops.yaml"))
        self.assertTrue(any("post-quantum" in e for e in errors), errors)

    def test_plaintext_value_is_rejected(self):
        content = fixture("pq.sops.yaml")
        start = content.index("password: ENC[")
        end = content.index("\n", start)
        content = content[:start] + "password: plaintext" + content[end:]
        errors = check_sops.check_file(write(content, "x.sops.yaml"))
        self.assertTrue(any("not encrypted" in e for e in errors), errors)

    def test_missing_sops_metadata(self):
        path = write("a: b\n", "x.sops.yaml")
        self.assertTrue(check_sops.check_file(path))

    def test_other_key_type_is_rejected(self):
        content = fixture("pq.sops.yaml").replace("sops:\n", "sops:\n    pgp:\n        - fp: ABC\n", 1)
        errors = check_sops.check_file(write(content, "x.sops.yaml"))
        self.assertTrue(any("pgp" in e for e in errors), errors)


class Configuration(unittest.TestCase):
    def test_sops_config_file_is_not_an_encrypted_file(self):
        path = write("creation_rules:\n  - age: age1pq1abc\n", ".sops.yaml")
        self.assertEqual(check_sops.check_file(path), [])


class PlaintextSecrets(unittest.TestCase):
    def test_kubernetes_secret_without_sops_is_rejected(self):
        path = write("apiVersion: v1\nkind: Secret\nmetadata:\n  name: a\nstringData:\n  x: y\n", "secret.yaml")
        errors = check_sops.check_file(path)
        self.assertTrue(any("Secret" in e for e in errors), errors)

    def test_secret_in_multi_document_file(self):
        path = write("kind: ConfigMap\n---\nkind: Secret\ndata:\n  x: eQ==\n", "multi.yaml")
        self.assertTrue(check_sops.check_file(path))

    def test_ordinary_yaml_passes(self):
        path = write("kind: ConfigMap\ndata:\n  x: y\n", "cm.yaml")
        self.assertEqual(check_sops.check_file(path), [])

    def test_secret_without_data_passes(self):
        # e.g. an empty Secret that an operator fills in
        path = write("kind: Secret\nmetadata:\n  name: a\n", "empty.yaml")
        self.assertEqual(check_sops.check_file(path), [])

    def test_helm_template_is_skipped(self):
        path = write("kind: Secret\ndata:\n  x: {{ .Values.x }}\n", "secret.yaml")
        self.assertEqual(check_sops.check_file(path), [])


class Main(unittest.TestCase):
    def test_exit_code(self):
        self.assertEqual(check_sops.main([os.path.join(FIX, "pq.sops.yaml")]), 0)
        self.assertEqual(check_sops.main([os.path.join(FIX, "legacy.sops.yaml")]), 1)


if __name__ == "__main__":
    unittest.main()
