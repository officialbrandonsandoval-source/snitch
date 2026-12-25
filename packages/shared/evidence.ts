// Shared Snitch evidence contract. Mirrors packages/evidence-core manifest fields.
export type IdentityMode = 'anonymous' | 'confidential' | 'identified';
export type CaptureRoute = 'glasses-import' | 'phone-recording' | 'phone-armed-mode' | 'dashcam-import' | 'other-import';
export type CaseState = 'draft' | 'sealed' | 'ready_to_submit' | 'submitted_to_agency' | 'agency_received' | 'agency_linked_to_case' | 'under_review' | 'referred' | 'outcome_recorded' | 'judgment_or_closed' | 'reward_qualified' | 'reward_approved' | 'reward_paid' | 'closed';
export interface EvidenceManifest {
  evidence_id: string;
  sealed_at_utc: string;
  sha256: string;
  witness_id: string;
  identity_mode: IdentityMode;
  incident_type: string;
  statement: string;
  capture_route: CaptureRoute;
  device?: string;
  location?: { latitude: number; longitude: number } | null;
}
export const EMERGENCY_RULE = 'Snitch is not 911. If someone is in danger, call 911 first.';
