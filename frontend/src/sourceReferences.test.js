import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeSourceReferences } from './sourceReferences.js';

test('normalizes and retains source citation details from API responses', () => {
  const references = normalizeSourceReferences([{
    source_filename: 'networking-notes.pdf',
    subject: 'Computer Networks',
    topic: 'TCP handshake',
    unit_number: 3,
    supporting_passage: 'The client sends SYN, then receives SYN-ACK.',
    source_id: 12,
    document_id: 34,
    chunk_id: 56,
    retrieval_score: 0.87654,
  }]);

  assert.deepEqual(references, [{
    source_filename: 'networking-notes.pdf',
    subject: 'Computer Networks',
    topic: 'TCP handshake',
    unit_number: 3,
    supporting_passage: 'The client sends SYN, then receives SYN-ACK.',
    source_id: 12,
    document_id: 34,
    chunk_id: 56,
    retrieval_score: 0.87654,
  }]);
});

test('treats missing historical citations and malformed references as empty', () => {
  assert.deepEqual(normalizeSourceReferences(undefined), []);
  assert.deepEqual(normalizeSourceReferences(null), []);
  assert.deepEqual(normalizeSourceReferences([null, 'legacy', [], {}]), [{
    source_filename: '',
    subject: '',
    topic: '',
    unit_number: null,
    supporting_passage: '',
    document_id: null,
    source_id: null,
    chunk_id: null,
    retrieval_score: null,
  }]);
});
