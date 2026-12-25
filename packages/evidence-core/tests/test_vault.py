import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snitch_vault import Vault  # noqa: E402


class VaultTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.vault = Vault(self.root / "vault")
        self.source = self.root / "clip.mp4"
        self.source.write_bytes(b"fake-video-bytes-for-testing" * 100)
        self.result = self.vault.import_file(
            self.source, witness_id="witness-test-1", incident_type="traffic-crash",
            statement="Staged test clip, not a real incident.",
            capture_route="glasses-import", device="test device")
        self.evidence_id = self.result["evidence_id"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_import_seals_and_verifies(self):
        check = self.vault.verify(self.evidence_id)
        self.assertTrue(check["ok"], check)
        self.assertEqual(check["expected_sha256"], check["actual_sha256"])
        shown = self.vault.show(self.evidence_id)
        self.assertEqual(shown["case"]["state"], "sealed")
        self.assertEqual([e["type"] for e in shown["custody"]], ["imported", "sealed"])

    def test_tamper_detection(self):
        ev_dir = self.vault.evidence_path(self.evidence_id)
        stored = ev_dir / "original.mp4"
        data = bytearray(stored.read_bytes())
        data[0] ^= 0xFF
        stored.write_bytes(bytes(data))
        check = self.vault.verify(self.evidence_id)
        self.assertFalse(check["ok"])
        self.assertTrue(any("altered" in p for p in check["problems"]))

    def test_manifest_tamper_detection(self):
        ev_dir = self.vault.evidence_path(self.evidence_id)
        manifest = json.loads((ev_dir / "manifest.json").read_text())
        manifest["statement"] = "changed after sealing"
        (ev_dir / "manifest.json").write_text(json.dumps(manifest))
        self.assertFalse(self.vault.verify(self.evidence_id)["ok"])

    def test_case_transitions_forward_only(self):
        self.vault.transition(self.evidence_id, "ready_to_submit")
        self.vault.transition(self.evidence_id, "submitted_to_agency",
                              agency_name="Test Agency")
        case = self.vault.transition(self.evidence_id, "agency_received")
        self.assertEqual(case["agency_name"], "Test Agency")
        with self.assertRaises(ValueError):
            self.vault.transition(self.evidence_id, "sealed")

    def test_delivery_package_is_manual_and_labeled(self):
        pkg = self.vault.delivery_package(self.evidence_id, agency_name="Test Agency")
        self.assertFalse(pkg["uploaded"])
        self.assertIn("PLACEHOLDER", pkg["secure_link"])
        with zipfile.ZipFile(pkg["zip"]) as z:
            names = z.namelist()
            placeholder = [n for n in names if n.endswith("SECURE-LINK-PLACEHOLDER.txt")][0]
            text = z.read(placeholder).decode()
        self.assertIn("NOT A REAL LINK", text)
        self.assertIn("NOTHING WAS UPLOADED", text)

    def test_reward_ledger_chain(self):
        entry = self.vault.reward_add(self.evidence_id, tier=1, amount_cents=2500,
                                      state="qualified", approver="operator",
                                      note="Ledger only, no payment processed")
        self.assertFalse(entry["payment_processed"])
        self.assertTrue(self.vault.reward_verify()["ok"])
        self.assertEqual(len(self.vault.reward_list(self.evidence_id)), 1)

    def test_review_page_exists(self):
        path = self.vault.write_review_page(self.evidence_id)
        text = path.read_text()
        self.assertIn("Witness review", text)
        self.assertIn("Nothing on this page was uploaded to police", text)


if __name__ == "__main__":
    unittest.main()
