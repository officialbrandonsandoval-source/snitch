#!/usr/bin/env python3
"""End to end proof: seal a sample file, verify it, tamper, detect tamper.

Uses a throwaway temp vault by default so it never touches real evidence.
Pass --keep to write the demo vault under ./demo-vault instead.
"""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from snitch_vault import Vault  # noqa: E402


def run(root: Path) -> int:
    sample = root / "sample-incident.mp4"
    sample.parent.mkdir(parents=True, exist_ok=True)
    sample.write_bytes(b"SNITCH STAGED SAMPLE VIDEO - not a real incident\n" * 200)
    vault = Vault(root / "vault")
    imported = vault.import_file(
        sample, witness_id="witness-demo", incident_type="staged-test",
        statement="Staged sample for verification only.",
        capture_route="glasses-import", device="demo")
    evidence_id = imported["evidence_id"]
    print(f"imported: {evidence_id}")
    print(f"sha256:   {imported['sha256']}")

    ok = vault.verify(evidence_id)
    print(f"verify after sealing: ok={ok['ok']} custody_events={ok['custody_events']}")
    assert ok["ok"], ok

    vault.transition(evidence_id, "ready_to_submit", note="Witness reviewed staged sample")
    pkg = vault.delivery_package(evidence_id, agency_name="Demo Agency (manual only)")
    print(f"delivery package: {pkg['zip']}")
    print(f"uploaded: {pkg['uploaded']}  secure_link: {pkg['secure_link']}")

    reward = vault.reward_add(evidence_id, tier=0, amount_cents=0, state="qualified",
                              approver="demo", note="Ledger proof only, no payment")
    print(f"reward ledger entry: {reward['reward_id']} payment_processed={reward['payment_processed']}")
    assert vault.reward_verify()["ok"]

    # Tamper with the stored copy and prove detection.
    stored = vault.evidence_path(evidence_id) / "original.mp4"
    data = bytearray(stored.read_bytes())
    data[10] ^= 0xFF
    stored.write_bytes(bytes(data))
    bad = vault.verify(evidence_id)
    print(f"verify after tampering: ok={bad['ok']} problems={bad['problems']}")
    assert not bad["ok"], "tamper was not detected"
    print("PASS: sealing, custody chain, manual package, reward ledger, and tamper detection all work.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true",
                        help="keep demo files under ./demo-vault instead of a temp dir")
    args = parser.parse_args()
    if args.keep:
        return run(Path(__file__).resolve().parent / "demo-vault")
    with tempfile.TemporaryDirectory() as tmp:
        return run(Path(tmp))


if __name__ == "__main__":
    raise SystemExit(main())
