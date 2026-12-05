"""Offline regressions for evidence integrity, persistence and CLI contracts."""

import contextlib
import copy
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from socint import core


def evidence(item_id="1", **kwargs):
    return {
        "platform": "hackernews", "type": "item", "id": item_id,
        "url": f"https://news.ycombinator.com/item?id={item_id}",
        "author": "example", "title": "Fixture", "text": "A public example.",
        "comments": [
            {"author": "reader", "body": "Thanks @example", "created_utc": 100},
            {"author": "other", "body": "A different view", "created_utc": 101},
        ],
    }


def invoke(*args):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            with patch.object(sys, "argv", ["socint", *args]):
                result = core.main()
        except SystemExit as exc:
            result = exc.code
    return result or 0, stdout.getvalue(), stderr.getvalue()


class MerkleTests(unittest.TestCase):
    def test_field_names_are_bound(self):
        self.assertNotEqual(core.compute_merkle_root({"author": "alice"}),
                            core.compute_merkle_root({"content": "alice"}))

    def test_values_cannot_be_swapped(self):
        self.assertNotEqual(core.compute_merkle_root({"author": "alice", "text": "hello"}),
                            core.compute_merkle_root({"author": "hello", "text": "alice"}))

    def test_json_types_are_bound(self):
        roots = {core.compute_merkle_root({"value": value})
                 for value in (123, "123", True, "True", None, "None")}
        self.assertEqual(len(roots), 6)

    def test_key_order_does_not_change_root(self):
        self.assertEqual(core.compute_merkle_root({"a": {"x": 1, "y": 2}, "b": 3}),
                         core.compute_merkle_root({"b": 3, "a": {"y": 2, "x": 1}}))

    def test_rejects_non_json_keys_and_numbers(self):
        for value in ({1: "value"}, {"a": {1: "value"}}, {"a": float("nan")},
                      {"a": float("inf")}):
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                core.compute_merkle_root(value)

    def test_seal_roundtrip_and_tampering(self):
        original = evidence()
        sealed = core.seal_evidence(original)
        self.assertNotIn("merkle_seal", original)
        self.assertTrue(core.verify_merkle_seal(json.loads(json.dumps(sealed))))
        for field in ("author", "actor_network", "vault_record_id"):
            altered = copy.deepcopy(sealed)
            altered[field] = "changed"
            self.assertFalse(core.verify_merkle_seal(altered))
        for field in ("sealed_at", "algorithm", "leaf_count", "merkle_root"):
            altered = copy.deepcopy(sealed)
            altered["merkle_seal"][field] = "changed"
            self.assertFalse(core.verify_merkle_seal(altered))

    def test_rejects_legacy_or_malformed_seals(self):
        for value in (None, [], {}, {"merkle_seal": None},
                      {"merkle_seal": {"merkle_root": "0" * 64}}):
            self.assertFalse(core.verify_merkle_seal(value))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fetch = patch.object(core.HackerNewsAdapter, "fetch_item", side_effect=evidence)
        self.mock_fetch = self.fetch.start()
        self.addCleanup(self.fetch.stop)

    def batch(self, lines):
        path = self.root / "targets.txt"
        path.write_text("\n".join(lines), encoding="utf-8")
        return str(path)

    def test_single_json_is_object_and_final_seal_verifies(self):
        code, output, _ = invoke("--url", evidence()["url"], "--format", "json",
                                 "--network", "--centrality-check", "--cib-matrix")
        self.assertEqual(code, 0)
        result = json.loads(output)
        self.assertIn("actor_network", result)
        self.assertIn("network_centrality", result)
        self.assertIn("coordinated_actions", result)
        self.assertTrue(core.verify_merkle_seal(result))

    def test_batch_json_is_array_and_ignores_indented_comments(self):
        batch = self.batch(["  # ignored", "", evidence()["url"], evidence("2")["url"]])
        code, output, _ = invoke("--batch", batch, "--format", "json")
        self.assertEqual(code, 0)
        result = json.loads(output)
        self.assertEqual([x["id"] for x in result], ["1", "2"])
        self.assertTrue(all(core.verify_merkle_seal(x) for x in result))

    def test_batch_failure_continues_and_returns_nonzero(self):
        def fetch(item_id, **kwargs):
            if item_id == "1":
                raise RuntimeError("fixture unavailable")
            return evidence(item_id)
        self.mock_fetch.side_effect = fetch
        batch = self.batch([evidence()["url"], evidence("2")["url"]])
        code, output, errors = invoke("--batch", batch, "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual([x["id"] for x in json.loads(output)], ["2"])
        self.assertIn("fixture unavailable", errors)

    def test_no_success_does_not_overwrite_existing_output(self):
        output = self.root / "evidence.json"
        output.write_text("keep", encoding="utf-8")
        code, _, _ = invoke("--url", "https://example.invalid/", "--output", str(output))
        self.assertNotEqual(code, 0)
        self.assertEqual(output.read_text(), "keep")

    def test_empty_batch_is_error(self):
        code, _, _ = invoke("--batch", self.batch(["  # empty", ""]), "--format", "json")
        self.assertNotEqual(code, 0)

    def test_exports_do_not_pollute_json_stdout(self):
        code, output, errors = invoke("--url", evidence()["url"], "--format", "json",
                                      "--export-dot", str(self.root / "network.dot"))
        self.assertEqual(code, 0)
        self.assertIsInstance(json.loads(output), dict)
        self.assertTrue((self.root / "network.dot").is_file())
        self.assertTrue(errors)

    def test_ambiguous_batch_exports_are_rejected_before_fetch(self):
        batch = self.batch([evidence()["url"], evidence("2")["url"]])
        code, _, _ = invoke("--batch", batch, "--export-dot", str(self.root / "network.dot"))
        self.assertEqual(code, 2)
        self.mock_fetch.assert_not_called()

    def test_invalid_bounds_and_conflicting_modes_are_rejected(self):
        for args in (("--limit", "0"), ("--depth", "-1"),
                     ("--batch", "missing.txt"), ("--pivot", "example")):
            with self.subTest(args=args):
                code, _, _ = invoke("--url", evidence()["url"], *args)
                self.assertEqual(code, 2)
        self.mock_fetch.assert_not_called()

    def test_vault_keeps_the_complete_emitted_document(self):
        db = self.root / "vault.db"
        code, output, _ = invoke("--url", evidence()["url"], "--format", "json", "--network",
                                 "--save-vault", "--vault-db", str(db))
        self.assertEqual(code, 0)
        result = json.loads(output)
        with contextlib.closing(sqlite3.connect(db)) as conn:
            row = conn.execute("SELECT record_id, evidence_json FROM socint_vault").fetchone()
        self.assertEqual(row[0], result["vault_record_id"])
        self.assertEqual(json.loads(row[1]), result)
        self.assertTrue(core.verify_merkle_seal(json.loads(row[1])))

    def test_verify_cli_and_checkout_entrypoint(self):
        path = self.root / "sealed.json"
        sealed = core.seal_evidence(evidence())
        path.write_text(json.dumps(sealed), encoding="utf-8")
        launcher = Path(__file__).resolve().parents[1] / "bin" / "socint"
        process = subprocess.run([sys.executable, str(launcher), "--verify", str(path)],
                                 capture_output=True, text=True, cwd=self.root)
        self.assertEqual(process.returncode, 0, process.stderr)
        sealed["title"] = "tampered"
        path.write_text(json.dumps(sealed), encoding="utf-8")
        self.assertEqual(invoke("--verify", str(path))[0], 1)

    def test_atomic_output_failure_preserves_previous_file(self):
        output = self.root / "capture.json"
        output.write_text("previous capture", encoding="utf-8")
        with patch.object(core.os, "replace", side_effect=OSError("replacement denied")):
            code, _, errors = invoke("--url", evidence()["url"], "--format", "json",
                                      "--output", str(output))
        self.assertEqual(code, 1)
        self.assertIn("replacement denied", errors)
        self.assertEqual(output.read_text(), "previous capture")
        self.assertEqual(list(self.root.iterdir()), [output])

    def test_verify_requires_every_batch_document_to_match(self):
        path = self.root / "batch.json"
        documents = [core.seal_evidence(evidence()), core.seal_evidence(evidence("2"))]
        path.write_text(json.dumps(documents), encoding="utf-8")
        self.assertEqual(invoke("--verify", str(path))[0], 0)
        documents[1]["comments"][0]["body"] = "altered"
        path.write_text(json.dumps(documents), encoding="utf-8")
        self.assertEqual(invoke("--verify", str(path))[0], 1)

    def test_verify_rejects_empty_legacy_malformed_and_duplicate_keys(self):
        path = self.root / "invalid.json"
        for content in ('[]', '{}', 'null', 'not json', '{"x":1,"x":2}'):
            path.write_text(content, encoding="utf-8")
            with self.subTest(content=content):
                self.assertEqual(invoke("--verify", str(path))[0], 1)


class VaultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "vault.db"

    def test_repeated_and_cross_platform_ids_preserve_captures(self):
        first = evidence()
        second = dict(first, platform="reddit")
        ids = [core.save_to_vault(item, self.db) for item in (first, second, first)]
        self.assertEqual(len(set(ids)), 3)
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM socint_vault").fetchone()[0], 3)

    def test_legacy_schema_migration_preserves_existing_row(self):
        # Construct only a synthetic legacy schema; no user database is opened.
        with contextlib.closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('''CREATE TABLE socint_vault (
                record_id TEXT PRIMARY KEY, platform TEXT NOT NULL, target_type TEXT NOT NULL,
                url TEXT NOT NULL, author TEXT, title TEXT, raw_content TEXT, metrics_json TEXT,
                epistemic_counts_json TEXT, snr_score REAL, captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
            conn.execute("INSERT INTO socint_vault (record_id, platform, target_type, url) VALUES ('old','x','post','https://example.org')")
        self.assertIn("old", core.vault_query("SELECT record_id FROM socint_vault", self.db))
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            self.assertNotIn("evidence_json", {row[1] for row in conn.execute("PRAGMA table_info(socint_vault)")})
        core.save_to_vault(evidence(), self.db)
        core.init_vault(self.db)
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            old = conn.execute("SELECT record_id, evidence_json FROM socint_vault WHERE record_id='old'").fetchone()
            self.assertEqual(old, ("old", None))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM socint_vault").fetchone()[0], 2)

    def test_explicit_capture_id_cannot_overwrite(self):
        item = dict(evidence(), vault_record_id="fixed-capture-id")
        core.save_to_vault(item, self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            core.save_to_vault(dict(item, text="changed"), self.db)
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("SELECT raw_content FROM socint_vault").fetchone()[0], item["text"])

    def test_invalid_seal_is_rejected_before_database_creation(self):
        item = core.seal_evidence(evidence())
        item["title"] = "altered"
        with self.assertRaises(ValueError):
            core.save_to_vault(item, self.db)
        self.assertFalse(self.db.exists())

    def test_read_query_does_not_create_database(self):
        with self.assertRaises(sqlite3.OperationalError):
            core.vault_query("SELECT 1", self.db)
        self.assertFalse(self.db.exists())


if __name__ == "__main__":
    unittest.main()
