export type VoiceTriggerOptions = {
  sensitivity?: number;
  onTrigger: () => void;
};

// Wake word detection is not implemented. The previous 5 second timer that
// pretended to listen was removed. Use a real on device wake word or speech
// recognizer, with explicit consent and a visible indicator, before shipping.
export function startVoiceTrigger(_options: VoiceTriggerOptions): never {
  throw new Error('Voice trigger is not implemented in this prototype.');
}
export function stopVoiceTrigger() {}
