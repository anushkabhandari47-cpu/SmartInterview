export function normalizeSourceReferences(references) {
  if (!Array.isArray(references)) return [];

  return references
    .filter((reference) => reference && typeof reference === 'object' && !Array.isArray(reference))
    .map((reference) => ({
      source_filename: typeof reference.source_filename === 'string' ? reference.source_filename : '',
      subject: typeof reference.subject === 'string' ? reference.subject : '',
      topic: typeof reference.topic === 'string' ? reference.topic : '',
      unit_number: Number.isFinite(reference.unit_number) ? reference.unit_number : null,
      supporting_passage: typeof reference.supporting_passage === 'string' ? reference.supporting_passage : '',
      document_id: Number.isFinite(reference.document_id) ? reference.document_id : null,
      source_id: Number.isFinite(reference.source_id) ? reference.source_id : null,
      chunk_id: Number.isFinite(reference.chunk_id) ? reference.chunk_id : null,
      retrieval_score: Number.isFinite(reference.retrieval_score) ? reference.retrieval_score : null,
    }));
}
