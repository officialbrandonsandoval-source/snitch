# Snitch

Witness evidence, sealed and tracked. A Meta glasses or phone wearer who
witnesses an accident or crime imports or records the video, Snitch seals the
original with SHA-256, a manifest, and a hash chained custody log, the witness
reviews and submits it through an agency approved route, and the case and any
reward eligibility are tracked in a ledger.

Emergency rule: Snitch is not 911. If someone is in danger, call 911 first.

## Honest status

Prototype. The verified piece today is `packages/evidence-core`: import,
seal, verify, tamper detection, manual agency delivery package, case states,
and reward ledger, covered by tests. There is no police upload, no agency
portal, no payment processing, and no glasses pre roll buffer. Meta glasses do
not currently expose a continuous raw video rewind buffer, so glasses video is
imported after capture. Phone Armed Mode rolling pre roll is a later phase.

## Layout

- `apps/mobile` Expo app, imported from the former snitch-frontend repo.
- `apps/api` FastAPI backend skeleton from the former snitch-backend folder.
- `apps/web` witness and agency portal placeholder, not deployed.
- `packages/evidence-core` verified evidence vault logic and tests.
- `packages/shared` shared TypeScript evidence contract.
- `docs/MIGRATION.md` how the two repos were combined and what remains.

Deployments, secrets, evidence storage, and agency access stay separate even
though the code lives in one repo. No real evidence or witness data in Git.

dont delete this. ever.
