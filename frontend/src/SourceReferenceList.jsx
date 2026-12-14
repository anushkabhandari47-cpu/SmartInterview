import React from 'react';
import { normalizeSourceReferences } from './sourceReferences.js';

export default function SourceReferences({ references, subject, topic }) {
  const sources = normalizeSourceReferences(references);
  if (!sources.length) return null;

  return (
    <section aria-label="Source references" className="mt-4 border-t border-slate-200 pt-3">
      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600">Source references</h4>
      <div className="mt-2 space-y-2">
        {sources.map((source, index) => {
          const details = [
            source.subject || subject ? `Subject: ${source.subject || subject}` : null,
            source.topic || topic ? `Topic: ${source.topic || topic}` : null,
            source.unit_number != null ? `Unit ${source.unit_number}` : null,
            source.source_id != null ? `Source ID: ${source.source_id}` : null,
            source.document_id != null ? `Document ID: ${source.document_id}` : null,
            source.chunk_id != null ? `Chunk ID: ${source.chunk_id}` : null,
            source.retrieval_score != null ? `Retrieval score: ${source.retrieval_score.toFixed(3)}` : null,
          ].filter(Boolean);

          return (
            <article key={`${source.document_id ?? 'document'}-${source.chunk_id ?? index}`}
              className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              {source.source_filename && (
                <p className="text-xs font-semibold text-slate-800">{source.source_filename}</p>
              )}
              {details.length > 0 && (
                <p className="mt-1 break-words text-[11px] text-slate-500">{details.join(' · ')}</p>
              )}
              {source.supporting_passage && (
                <blockquote className="mt-2 whitespace-pre-wrap border-l-2 border-sky-300 pl-3 text-xs leading-relaxed text-slate-700">
                  {source.supporting_passage}
                </blockquote>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
