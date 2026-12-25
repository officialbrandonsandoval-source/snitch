// Encryption is not implemented in the mobile prototype. The previous XOR
// placeholder was removed because it was not encryption. Use platform
// keystore backed keys and audited libraries before handling real evidence.
export async function encryptPayload(_payload: ArrayBuffer, _sharedSecret: string): Promise<never> {
  throw new Error('Encryption is not implemented in this prototype.');
}
export async function decryptPayload(_payload: ArrayBuffer, _sharedSecret: string): Promise<never> {
  throw new Error('Encryption is not implemented in this prototype.');
}
