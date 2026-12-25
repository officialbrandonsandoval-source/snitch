#!/usr/bin/env python3
"""Snitch evidence vault MVP. Local only, Python standard library only.

Honest scope: this seals imported files with SHA-256, writes a manifest and a
hash chained custody log, tracks case states, creates a manual delivery
package, and keeps a reward ledger. It does NOT upload to police, does NOT
encrypt evidence, and does NOT pay anyone. The secure link it writes is a
clearly labeled placeholder.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import mimetypes
import os
import shutil
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CASE_STATES = [
    "draft",
    "sealed",
    "ready_to_submit",
    "submitted_to_agency",
    "agency_received",
    "agency_linked_to_case",
    "under_review",
    "referred",
    "outcome_recorded",
    "judgment_or_closed",
    "reward_qualified",
    "reward_approved",
    "reward_paid",
    "closed",
]

# Forward only, with a few practical skips. No state may move backward.
ALLOWED_TRANSITIONS = {
    "draft": {"sealed", "closed"},
    "sealed": {"ready_to_submit", "closed"},
    "ready_to_submit": {"submitted_to_agency", "closed"},
    "submitted_to_agency": {"agency_received", "closed"},
    "agency_received": {"agency_linked_to_case", "under_review", "closed"},
    "agency_linked_to_case": {"under_review", "referred", "closed"},
    "under_review": {"referred", "outcome_recorded", "judgment_or_closed", "closed"},
    "referred": {"outcome_recorded", "judgment_or_closed", "closed"},
    "outcome_recorded": {"judgment_or_closed", "reward_qualified", "closed"},
    "judgment_or_closed": {"reward_qualified", "closed"},
    "reward_qualified": {"reward_approved", "closed"},
    "reward_approved": {"reward_paid", "closed"},
    "reward_paid": {"closed"},
    "closed": set(),
}

REWARD_TIERS = {
    0: "Verified submission accepted by agency",
    1: "Footage materially helps identify suspect, vehicle, or fault",
    2: "Arrest, citation, charge, or liability determination based in part on footage",
    3: "Conviction, plea, civil judgment, or settlement where footage was material",
    4: "Exceptional public safety value, manually approved",
}
REWARD_STATES = ["qualified", "approved", "paid", "denied"]


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def append_jsonl(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, sort_keys=True) + "\n")
    os.chmod(path, 0o600)


def read_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class Vault:
    def __init__(self, root: Path):
        self.root = Path(root).expanduser()
        self.evidence_dir = self.root / "evidence"
        self.exports_dir = self.root / "exports"
        self.rewards_path = self.root / "rewards" / "reward-ledger.jsonl"

    def init(self) -> dict:
        for d in [self.root, self.evidence_dir, self.exports_dir, self.root / "rewards"]:
            d.mkdir(parents=True, exist_ok=True)
            os.chmod(d, 0o700)
        meta_path = self.root / "vault.json"
        if not meta_path.exists():
            write_json(meta_path, {
                "format": "snitch-evidence-vault",
                "version": 1,
                "created_at_utc": now_utc(),
                "storage": "private local filesystem only",
                "encryption": "none in this MVP; rely on OS disk encryption",
                "police_upload": "none; manual delivery package only",
            })
        if not self.rewards_path.exists():
            self.rewards_path.touch()
            os.chmod(self.rewards_path, 0o600)
        return {"vault": str(self.root), "initialized": True}

    def evidence_path(self, evidence_id: str) -> Path:
        # Reject path traversal in ids.
        if not evidence_id or "/" in evidence_id or "\\" in evidence_id or evidence_id in {".", ".."}:
            raise ValueError("invalid evidence id")
        return self.evidence_dir / evidence_id

    def _custody_append(self, ev_dir: Path, event_type: str, actor: str, details: dict) -> dict:
        path = ev_dir / "custody.jsonl"
        events = read_jsonl(path)
        prev = events[-1]["event_hash"] if events else "GENESIS"
        event = {
            "seq": len(events) + 1,
            "at_utc": now_utc(),
            "type": event_type,
            "actor": actor,
            "details": details,
            "prev_hash": prev,
        }
        event["event_hash"] = sha256_bytes(canonical(event))
        append_jsonl(path, event)
        return event

    def import_file(self, source: Path, *, witness_id: str, incident_type: str,
                    statement: str = "", capture_route: str = "import",
                    captured_at_utc: str | None = None, location: str | None = None,
                    identity_mode: str = "confidential", device: str = "") -> dict:
        self.init()
        source = Path(source).expanduser()
        if not source.is_file():
            raise FileNotFoundError(f"source file not found: {source}")
        if identity_mode not in {"anonymous", "confidential", "identified"}:
            raise ValueError("identity_mode must be anonymous, confidential, or identified")
        evidence_id = "ev_" + uuid.uuid4().hex[:16]
        ev_dir = self.evidence_path(evidence_id)
        ev_dir.mkdir(parents=True)
        os.chmod(ev_dir, 0o700)
        suffix = source.suffix.lower()
        stored_name = f"original{suffix}"
        stored = ev_dir / stored_name
        # Copy, never move or edit the witness original.
        shutil.copyfile(source, stored)
        os.chmod(stored, 0o600)
        digest = sha256_file(stored)
        source_digest = sha256_file(source)
        if digest != source_digest:
            raise IOError("copy verification failed: stored hash differs from source hash")
        mime, _ = mimetypes.guess_type(source.name)
        manifest = {
            "format": "snitch-evidence-manifest",
            "version": 1,
            "evidence_id": evidence_id,
            "sealed_at_utc": now_utc(),
            "original_filename": source.name,
            "stored_filename": stored_name,
            "sha256": digest,
            "size_bytes": stored.stat().st_size,
            "mime_type": mime or "application/octet-stream",
            "witness_id": witness_id,
            "identity_mode": identity_mode,
            "incident_type": incident_type,
            "statement": statement,
            "capture_route": capture_route,
            "captured_at_utc": captured_at_utc,
            "location": location,
            "device": device,
            "hash_algorithm": "SHA-256",
            "encryption": "none in this MVP",
            "notes": "Original stored copy is never edited in place. Derivatives must be separate files.",
        }
        manifest["manifest_hash"] = sha256_bytes(canonical({k: v for k, v in manifest.items()}))
        write_json(ev_dir / "manifest.json", manifest)
        case = {
            "evidence_id": evidence_id,
            "state": "sealed",
            "agency_name": None,
            "agency_case_number": None,
            "outcome": None,
            "updated_at_utc": now_utc(),
            "history": [{"state": "sealed", "at_utc": now_utc(), "note": "Imported and sealed locally"}],
        }
        write_json(ev_dir / "case.json", case)
        self._custody_append(ev_dir, "imported", witness_id, {"source_filename": source.name, "capture_route": capture_route})
        self._custody_append(ev_dir, "sealed", "snitch-vault", {"sha256": digest, "size_bytes": manifest["size_bytes"]})
        self.write_review_page(evidence_id)
        return {"evidence_id": evidence_id, "sha256": digest, "state": "sealed",
                "manifest": str(ev_dir / "manifest.json")}

    def list_evidence(self) -> list:
        self.init()
        out = []
        for ev_dir in sorted(self.evidence_dir.iterdir()) if self.evidence_dir.exists() else []:
            if (ev_dir / "manifest.json").exists():
                m = read_json(ev_dir / "manifest.json")
                c = read_json(ev_dir / "case.json") if (ev_dir / "case.json").exists() else {}
                out.append({"evidence_id": m["evidence_id"], "incident_type": m.get("incident_type"),
                            "sealed_at_utc": m.get("sealed_at_utc"), "sha256": m.get("sha256"),
                            "state": c.get("state")})
        return out

    def show(self, evidence_id: str) -> dict:
        ev_dir = self.evidence_path(evidence_id)
        return {
            "manifest": read_json(ev_dir / "manifest.json"),
            "case": read_json(ev_dir / "case.json"),
            "custody": read_jsonl(ev_dir / "custody.jsonl"),
        }

    def verify(self, evidence_id: str) -> dict:
        ev_dir = self.evidence_path(evidence_id)
        manifest = read_json(ev_dir / "manifest.json")
        stored = ev_dir / manifest["stored_filename"]
        problems = []
        if not stored.exists():
            problems.append("stored original is missing")
            actual = None
        else:
            actual = sha256_file(stored)
            if actual != manifest["sha256"]:
                problems.append("stored original hash does not match manifest: file was altered or corrupted")
            if stored.stat().st_size != manifest["size_bytes"]:
                problems.append("stored original size does not match manifest")
        expected_manifest_hash = sha256_bytes(canonical(
            {k: v for k, v in manifest.items() if k != "manifest_hash"}))
        if expected_manifest_hash != manifest.get("manifest_hash"):
            problems.append("manifest hash does not match manifest contents: manifest was altered")
        events = read_jsonl(ev_dir / "custody.jsonl")
        prev = "GENESIS"
        for i, event in enumerate(events, start=1):
            if event.get("seq") != i:
                problems.append(f"custody seq gap at event {i}")
            if event.get("prev_hash") != prev:
                problems.append(f"custody chain broken at event {i}")
            check = {k: v for k, v in event.items() if k != "event_hash"}
            if sha256_bytes(canonical(check)) != event.get("event_hash"):
                problems.append(f"custody event {i} hash mismatch: event was altered")
            prev = event.get("event_hash")
        return {"evidence_id": evidence_id, "ok": not problems, "problems": problems,
                "expected_sha256": manifest["sha256"], "actual_sha256": actual,
                "custody_events": len(events)}

    def transition(self, evidence_id: str, new_state: str, *, actor: str = "operator",
                   note: str = "", agency_name: str | None = None,
                   agency_case_number: str | None = None, outcome: str | None = None) -> dict:
        if new_state not in CASE_STATES:
            raise ValueError(f"unknown state {new_state}; valid: {', '.join(CASE_STATES)}")
        ev_dir = self.evidence_path(evidence_id)
        case = read_json(ev_dir / "case.json")
        current = case["state"]
        if new_state not in ALLOWED_TRANSITIONS[current]:
            raise ValueError(f"transition {current} -> {new_state} is not allowed; "
                             f"allowed next: {sorted(ALLOWED_TRANSITIONS[current]) or 'none'}")
        case["state"] = new_state
        case["updated_at_utc"] = now_utc()
        if agency_name is not None:
            case["agency_name"] = agency_name
        if agency_case_number is not None:
            case["agency_case_number"] = agency_case_number
        if outcome is not None:
            case["outcome"] = outcome
        case["history"].append({"state": new_state, "at_utc": now_utc(), "note": note})
        write_json(ev_dir / "case.json", case)
        self._custody_append(ev_dir, "case_state_changed", actor,
                             {"from": current, "to": new_state, "note": note,
                              "agency_name": case.get("agency_name"),
                              "agency_case_number": case.get("agency_case_number")})
        self.write_review_page(evidence_id)
        return case

    def delivery_package(self, evidence_id: str, *, agency_name: str = "",
                         include_original: bool = True) -> dict:
        """Create a manual delivery zip. No upload happens."""
        check = self.verify(evidence_id)
        if not check["ok"]:
            raise ValueError(f"refusing to package unverified evidence: {check['problems']}")
        ev_dir = self.evidence_path(evidence_id)
        manifest = read_json(ev_dir / "manifest.json")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        pkg_dir = self.exports_dir / f"{evidence_id}-delivery-{stamp}"
        pkg_dir.mkdir(parents=True)
        os.chmod(pkg_dir, 0o700)
        for name in ["manifest.json", "custody.jsonl", "case.json"]:
            shutil.copyfile(ev_dir / name, pkg_dir / name)
        if include_original:
            shutil.copyfile(ev_dir / manifest["stored_filename"], pkg_dir / manifest["stored_filename"])
        placeholder = (
            "PLACEHOLDER SECURE LINK - NOT A REAL LINK - NOTHING WAS UPLOADED\n"
            f"Evidence: {evidence_id}\n"
            f"Intended agency (manual delivery): {agency_name or 'not specified'}\n"
            "A production system would generate an expiring, authenticated agency link here.\n"
            "This MVP does not host files, does not contact police, and does not encrypt the package.\n"
            "Deliver this package only through an agency approved route.\n"
        )
        (pkg_dir / "SECURE-LINK-PLACEHOLDER.txt").write_text(placeholder, encoding="utf-8")
        readme = (
            f"Snitch manual agency delivery package\nEvidence ID: {evidence_id}\n"
            f"SHA-256: {manifest['sha256']}\nSealed at (UTC): {manifest['sealed_at_utc']}\n"
            f"Incident type: {manifest.get('incident_type')}\n\n"
            "Verify: recompute SHA-256 of the original file and compare with manifest.json.\n"
            "This package was created locally. Snitch did not upload it anywhere.\n"
            "If someone is in danger, call 911 first. Snitch is not an emergency service.\n"
        )
        (pkg_dir / "README.txt").write_text(readme, encoding="utf-8")
        checksums = []
        for p in sorted(pkg_dir.iterdir()):
            checksums.append(f"{sha256_file(p)}  {p.name}")
        (pkg_dir / "checksums.sha256").write_text("\n".join(checksums) + "\n", encoding="utf-8")
        zip_path = pkg_dir.with_suffix(".zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(pkg_dir.iterdir()):
                z.write(p, arcname=f"{pkg_dir.name}/{p.name}")
        os.chmod(zip_path, 0o600)
        self._custody_append(ev_dir, "delivery_package_created", "operator",
                             {"agency_name": agency_name, "package": zip_path.name,
                              "uploaded": False, "secure_link": "placeholder only"})
        return {"evidence_id": evidence_id, "package_dir": str(pkg_dir), "zip": str(zip_path),
                "uploaded": False, "secure_link": "PLACEHOLDER ONLY - not a real link"}

    def reward_add(self, evidence_id: str, tier: int, amount_cents: int, *,
                   state: str = "qualified", approver: str = "", note: str = "") -> dict:
        self.init()
        if tier not in REWARD_TIERS:
            raise ValueError("tier must be 0 to 4")
        if state not in REWARD_STATES:
            raise ValueError(f"state must be one of {REWARD_STATES}")
        if amount_cents < 0:
            raise ValueError("amount_cents cannot be negative")
        # Evidence must exist.
        self.show(evidence_id)
        entries = read_jsonl(self.rewards_path)
        prev = entries[-1]["entry_hash"] if entries else "GENESIS"
        entry = {
            "reward_id": "rw_" + uuid.uuid4().hex[:12],
            "evidence_id": evidence_id,
            "tier": tier,
            "tier_meaning": REWARD_TIERS[tier],
            "amount_cents": amount_cents,
            "currency": "USD",
            "state": state,
            "approver": approver,
            "note": note,
            "at_utc": now_utc(),
            "prev_hash": prev,
            "payment_processed": False,
        }
        entry["entry_hash"] = sha256_bytes(canonical(entry))
        append_jsonl(self.rewards_path, entry)
        ev_dir = self.evidence_path(evidence_id)
        self._custody_append(ev_dir, "reward_ledger_entry", approver or "operator",
                             {"reward_id": entry["reward_id"], "tier": tier,
                              "amount_cents": amount_cents, "state": state})
        return entry

    def reward_list(self, evidence_id: str | None = None) -> list:
        entries = read_jsonl(self.rewards_path)
        if evidence_id:
            entries = [e for e in entries if e["evidence_id"] == evidence_id]
        return entries

    def reward_verify(self) -> dict:
        entries = read_jsonl(self.rewards_path)
        problems = []
        prev = "GENESIS"
        for i, entry in enumerate(entries, start=1):
            if entry.get("prev_hash") != prev:
                problems.append(f"reward chain broken at entry {i}")
            check = {k: v for k, v in entry.items() if k != "entry_hash"}
            if sha256_bytes(canonical(check)) != entry.get("entry_hash"):
                problems.append(f"reward entry {i} hash mismatch")
            prev = entry.get("entry_hash")
        return {"ok": not problems, "problems": problems, "entries": len(entries)}

    def write_review_page(self, evidence_id: str) -> Path:
        ev_dir = self.evidence_path(evidence_id)
        data = self.show(evidence_id)
        m, c, custody = data["manifest"], data["case"], data["custody"]
        rows = "".join(
            f"<tr><td>{e['seq']}</td><td>{html.escape(e['at_utc'])}</td>"
            f"<td>{html.escape(e['type'])}</td><td>{html.escape(e['actor'])}</td></tr>"
            for e in custody)
        history = "".join(
            f"<li>{html.escape(h['at_utc'])} - {html.escape(h['state'])}"
            f"{' - ' + html.escape(h['note']) if h.get('note') else ''}</li>"
            for h in c.get("history", []))
        page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Snitch witness review {html.escape(evidence_id)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
code{{word-break:break-all}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.35rem .6rem}}
.warn{{background:#fff3cd;border:1px solid #e0c36a;padding:1rem;border-radius:.5rem}}</style></head>
<body>
<h1>Witness review</h1>
<p class="warn"><strong>Local MVP only.</strong> Nothing on this page was uploaded to police.
No encryption is applied by this prototype. If someone is in danger, call 911 first.</p>
<p><strong>Evidence ID:</strong> {html.escape(evidence_id)}<br>
<strong>State:</strong> {html.escape(str(c.get('state')))}<br>
<strong>Incident type:</strong> {html.escape(str(m.get('incident_type')))}<br>
<strong>Original file:</strong> {html.escape(str(m.get('original_filename')))}<br>
<strong>Sealed at (UTC):</strong> {html.escape(str(m.get('sealed_at_utc')))}<br>
<strong>SHA-256:</strong> <code>{html.escape(str(m.get('sha256')))}</code><br>
<strong>Identity mode:</strong> {html.escape(str(m.get('identity_mode')))}</p>
<h2>Witness statement</h2><p>{html.escape(str(m.get('statement') or 'No statement recorded.'))}</p>
<h2>Case history</h2><ul>{history}</ul>
<h2>Chain of custody</h2>
<table><tr><th>#</th><th>UTC</th><th>Event</th><th>Actor</th></tr>{rows}</table>
<p>Verify from the CLI: <code>python3 snitch_vault.py verify {html.escape(evidence_id)}</code></p>
</body></html>
"""
        path = ev_dir / "review.html"
        path.write_text(page, encoding="utf-8")
        os.chmod(path, 0o600)
        return path


def print_json(obj) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Snitch evidence vault MVP (local only)")
    parser.add_argument("--vault", default=str(Path.home() / "workspace/snitch/mvp/vault"),
                        help="vault directory (default ~/workspace/snitch/mvp/vault)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("import", help="import and seal a video or other evidence file")
    p.add_argument("file")
    p.add_argument("--witness-id", required=True)
    p.add_argument("--incident-type", required=True)
    p.add_argument("--statement", default="")
    p.add_argument("--capture-route", default="import",
                   choices=["import", "glasses-import", "phone-record", "dashcam-import", "other"])
    p.add_argument("--captured-at-utc", default=None)
    p.add_argument("--location", default=None, help="only with witness consent")
    p.add_argument("--identity-mode", default="confidential",
                   choices=["anonymous", "confidential", "identified"])
    p.add_argument("--device", default="")
    sub.add_parser("list")
    for name in ["show", "verify", "review"]:
        p = sub.add_parser(name)
        p.add_argument("evidence_id")
    p = sub.add_parser("transition")
    p.add_argument("evidence_id")
    p.add_argument("state", choices=CASE_STATES)
    p.add_argument("--actor", default="operator")
    p.add_argument("--note", default="")
    p.add_argument("--agency-name", default=None)
    p.add_argument("--agency-case-number", default=None)
    p.add_argument("--outcome", default=None)
    p = sub.add_parser("package", help="create manual delivery package; uploads nothing")
    p.add_argument("evidence_id")
    p.add_argument("--agency-name", default="")
    p.add_argument("--no-original", action="store_true")
    p = sub.add_parser("reward-add")
    p.add_argument("evidence_id")
    p.add_argument("--tier", type=int, required=True, choices=sorted(REWARD_TIERS))
    p.add_argument("--amount-cents", type=int, required=True)
    p.add_argument("--state", default="qualified", choices=REWARD_STATES)
    p.add_argument("--approver", default="")
    p.add_argument("--note", default="")
    p = sub.add_parser("reward-list")
    p.add_argument("--evidence-id", default=None)
    sub.add_parser("reward-verify")
    p = sub.add_parser("serve", help="serve witness review pages on localhost only")
    p.add_argument("--port", type=int, default=8765)

    args = parser.parse_args(argv)
    vault = Vault(Path(args.vault))
    try:
        if args.cmd == "init":
            print_json(vault.init())
        elif args.cmd == "import":
            print_json(vault.import_file(
                Path(args.file), witness_id=args.witness_id, incident_type=args.incident_type,
                statement=args.statement, capture_route=args.capture_route,
                captured_at_utc=args.captured_at_utc, location=args.location,
                identity_mode=args.identity_mode, device=args.device))
        elif args.cmd == "list":
            print_json(vault.list_evidence())
        elif args.cmd == "show":
            print_json(vault.show(args.evidence_id))
        elif args.cmd == "verify":
            result = vault.verify(args.evidence_id)
            print_json(result)
            return 0 if result["ok"] else 1
        elif args.cmd == "review":
            print(vault.write_review_page(args.evidence_id))
        elif args.cmd == "transition":
            print_json(vault.transition(args.evidence_id, args.state, actor=args.actor,
                                        note=args.note, agency_name=args.agency_name,
                                        agency_case_number=args.agency_case_number,
                                        outcome=args.outcome))
        elif args.cmd == "package":
            print_json(vault.delivery_package(args.evidence_id, agency_name=args.agency_name,
                                              include_original=not args.no_original))
        elif args.cmd == "reward-add":
            print_json(vault.reward_add(args.evidence_id, args.tier, args.amount_cents,
                                        state=args.state, approver=args.approver, note=args.note))
        elif args.cmd == "reward-list":
            print_json(vault.reward_list(args.evidence_id))
        elif args.cmd == "reward-verify":
            result = vault.reward_verify()
            print_json(result)
            return 0 if result["ok"] else 1
        elif args.cmd == "serve":
            vault.init()
            handler = lambda *a, **kw: SimpleHTTPRequestHandler(*a, directory=str(vault.root), **kw)
            server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
            print(f"Serving local review pages at http://127.0.0.1:{args.port}/evidence/ (Ctrl+C to stop)")
            server.serve_forever()
    except (FileNotFoundError, ValueError, IOError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
