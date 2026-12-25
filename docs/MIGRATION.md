# Monorepo migration, December 25, 2026

Brandon approved combining the repos on December 25, 2026.

## What moved

- `snitch-frontend` (Expo 54 app, 3 commits, head 2ba8e85) imported under
  `apps/mobile`. Binary icon assets were not carried by the snapshot push and
  remain in snitch-frontend history; re-add them from that repo before a store
  build.
- `snitch/snitch-backend` moved to `apps/api` in this branch. The old
  `snitch-backend/` folder at repo root is superseded; removing root legacy
  files, including the committed `.npm-cache`, is a follow-up cleanup commit
  because snapshot pushes cannot delete files.
- Verified evidence vault from the local MVP ported to
  `packages/evidence-core` with its tests and demo verifier.
- `packages/shared` added for the TypeScript evidence contract.
- `apps/web` added as a documented placeholder only.
- Privacy and terms placeholders moved to `docs/legal` in this branch. They
  are not adequate for launch and need attorney review.

## Fake claims removed

- Home screen no longer sends fake audio, hardcoded coordinates, or a demo
  secret, and no longer claims authorities received anything.
- `uploadToCops` now throws a clear not implemented error instead of
  returning a fake queued case id.
- `cryptoE2EE` XOR placeholder removed; the module now states encryption is
  not implemented and refuses to pretend.
- Voice trigger no longer fires after 5 seconds; it reports not implemented.
- Recording, upload, reward, timeline, and submission screens no longer show
  hardcoded GPS lock, upload progress, earnings, tiers, or submitted status
  as if they were real. They label demo data as demo or empty states.

## History note

This branch was created with a snapshot push through the GitHub connector,
which cannot graft the snitch-frontend commit graph into this repo. Frontend
history remains intact in the snitch-frontend repo, which must not be deleted.
Archive snitch-frontend only after this monorepo branch is merged and verified,
with a README pointing here. A true history graft needs a local git subtree
push with direct git credentials.

## Still placeholder

Police upload, agency portal, accounts, encryption at rest beyond OS disk
encryption, trusted timestamps, device signing, object lock storage, payment
processing, glasses pre roll, and production identity. Rotate any secret that
ever appeared in either repo before production use. The six Dependabot PRs on
the old Expo 49 app are superseded by the Expo 54 mobile baseline.
