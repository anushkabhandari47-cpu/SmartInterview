/**
 * Tavus CVI (Conversational Video Interface) Provider Adapter
 * References: https://www.tavus.io/cvi | https://docs.tavus.io/
 *
 * Security rule: Never expose TAVUS_API_KEY in frontend code.
 * A live Tavus CVI session requires a backend-provisioned `conversation_url`
 * created via Tavus Conversations API using TAVUS_API_KEY, replica_id, and persona_id.
 */

export function getTavusCviStatus(session) {
  const conversationUrl =
    session?.tavus_conversation_url ||
    (typeof import.meta !== 'undefined' && import.meta.env?.VITE_TAVUS_CONVERSATION_URL) ||
    '';

  if (conversationUrl && /^https:\/\/.+/.test(conversationUrl)) {
    return {
      configured: true,
      provider: 'tavus-cvi',
      conversationUrl,
      lipSyncActive: true,
      reason: 'Connected to live Tavus CVI session.',
    };
  }

  return {
    configured: false,
    provider: 'tavus-cvi',
    conversationUrl: '',
    lipSyncActive: false,
    reason:
      'Tavus CVI live lip-sync requires a backend-provisioned conversation_url (TAVUS_API_KEY, replica_id, persona_id).',
  };
}
