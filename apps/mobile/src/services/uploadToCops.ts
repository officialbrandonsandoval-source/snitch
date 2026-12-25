export type EvidencePayload = {
  audioSamples: Float32Array;
  location?: { latitude: number; longitude: number };
  timestamp: string;
};

// Not implemented. Snitch has no police upload integration. Evidence is
// sealed in packages/evidence-core and delivered manually through an agency
// approved route until an agency agreement exists. Never return a fake
// case id or claim an agency received anything.
export async function uploadToCops(_payload: EvidencePayload): Promise<never> {
  throw new Error('Agency upload is not implemented. Seal the evidence and use a manual agency approved delivery route.');
}
