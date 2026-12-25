# Snitch Evidence Vault MVP

Local prototype built December 25, 2026 from `../AUDIT-AND-BUILD-PLAN.md`.
Python 3 standard library only. No installs, no network, no accounts.

## Honest scope

What works:

- Import a video file (glasses import, phone recording, dashcam, any file).
- Seal the stored copy with SHA-256 and verify the copy matches the source.
- Manifest JSON with evidence id, UTC seal timestamp, file metadata, witness id,
  identity mode, incident type, statement, capture route, optional location
  (only with witness consent), and device.
- Hash chained chain of custody log. Altering an event breaks verification.
- Private local storage layout with owner only permissions (folders 700, files 600).
- Witness review page per evidence item, plus a localhost only server.
- Manual agency delivery package (folder and zip) with manifest, custody log,
  case record, checksums, original file, and a clearly labeled secure link
  placeholder.
- Case tracking states with forward only transitions.
- Append only, hash chained reward ledger with tiers 0 to 4.

What is placeholder or absent, on purpose:

- No police upload. Nothing is sent anywhere. Delivery is manual through an
  agency approved route.
- The secure link is a labeled placeholder text file, not a real link.
- No encryption. The vault relies on OS disk encryption. Do not store real
  evidence here for production use.
- No payment processing. Reward entries record qualification, approval, or a
  paid state someone entered manually. `payment_processed` is always false.
- No accounts, no agency portal, no trusted timestamp authority, no device
  signing key, no object lock storage. Those are production steps.
- No glasses pre roll. Meta glasses do not currently give Muse a continuous
  raw video rewind buffer. Import glasses video after capture, or build phone
  Armed Mode later for true 15 to 35 second pre roll.

Emergency rule: Snitch is not 911. If someone is in danger, call 911 first.

## Storage layout

```text
vault/
  vault.json
  evidence/
    ev_<id>/
      original.<ext>     stored copy, never edited in place
      manifest.json      seal record with SHA-256 and manifest hash
      custody.jsonl      hash chained custody events
      case.json          case state and history
      review.html        witness review page
  exports/
    ev_<id>-delivery-<utc>/   manual delivery package folder
    ev_<id>-delivery-<utc>.zip
  rewards/
    reward-ledger.jsonl  hash chained reward entries
```

## Run it

From this folder:

```bash
cd ~/workspace/snitch/mvp

# Prove it works, including tamper detection, in a throwaway temp vault
python3 verify_demo.py

# Run the test suite
python3 -m unittest discover -s tests -v

# Initialize the default vault at ~/workspace/snitch/mvp/vault
python3 snitch_vault.py init

# Import and seal a real glasses or phone video
python3 snitch_vault.py import /path/to/video.mp4 \
  --witness-id witness-brandon \
  --incident-type traffic-crash \
  --statement "What I saw, in my own words." \
  --capture-route glasses-import \
  --device "Ray-Ban Meta Wayfarer" \
  --identity-mode confidential

python3 snitch_vault.py list
python3 snitch_vault.py show ev_<id>
python3 snitch_vault.py verify ev_<id>
python3 snitch_vault.py review ev_<id>
```

Case tracking, forward only:

```bash
python3 snitch_vault.py transition ev_<id> ready_to_submit --note "Witness reviewed"
python3 snitch_vault.py transition ev_<id> submitted_to_agency --agency-name "Agency name"
python3 snitch_vault.py transition ev_<id> agency_received
python3 snitch_vault.py transition ev_<id> agency_linked_to_case --agency-case-number "2026-0001"
```

States: draft, sealed, ready_to_submit, submitted_to_agency, agency_received,
agency_linked_to_case, under_review, referred, outcome_recorded,
judgment_or_closed, reward_qualified, reward_approved, reward_paid, closed.

Manual delivery package. This uploads nothing:

```bash
python3 snitch_vault.py package ev_<id> --agency-name "Agency name"
```

Reward ledger. Records only, pays nobody:

```bash
python3 snitch_vault.py reward-add ev_<id> --tier 1 --amount-cents 2500 \
  --state qualified --approver operator --note "Why this tier"
python3 snitch_vault.py reward-list
python3 snitch_vault.py reward-verify
```

Witness review pages on localhost only:

```bash
python3 snitch_vault.py serve --port 8765
# then open http://127.0.0.1:8765/evidence/
```

Use a different vault location with `--vault /path/to/vault` before the command.

## Seeded demo record

A staged sample was imported to prove the flow. It is not a real incident:
evidence `ev_c36b917b11b240b6`, state `ready_to_submit`, with a manual delivery
package in `vault/exports/` and a zero dollar tier 0 reward ledger entry.

## Next step: combine the repos

Per the audit, combine `snitch` and `snitch-frontend` into one monorepo when
Brandon approves. Nothing on GitHub was modified by this MVP.

1. Freeze both repos.
2. Keep `snitch` as the surviving repo. Import `snitch-frontend` history under
   `apps/mobile` with git subtree or git filter-repo so history is preserved.
3. Move the backend to `apps/api`. Port this vault logic into
   `packages/evidence-core` (manifest, hashing, custody, verification) and the
   API, instead of the placeholder services.
4. Add `apps/web` for witness and agency portal. Keep deployments, secrets,
   evidence storage, and agency access separate inside the monorepo.
5. Archive `snitch-frontend`, do not delete it. Close the six Dependabot PRs
   as superseded by the Expo 54 baseline.
6. Remove every fake claim before any demo: fake authority alert, fake
   earnings, fake GPS, fake upload progress, demo secret, hardcoded coordinates.
7. Rotate any secret that ever appeared in either repo before production use.
