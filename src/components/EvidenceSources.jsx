import React from 'react';

export default function EvidenceSources({ sources = [], indexedAt }) {
  if (!sources.length) return null;
  return (
    <details className="text-xs text-slate-400 border-t border-slate-700 pt-3" data-evidence-sources>
      <summary className="cursor-pointer font-semibold text-slate-300">Sources used ({sources.length})</summary>
      <p className="my-2">Snapshot indexed {new Date(indexedAt).toLocaleString()}. Source pages can change after indexing.</p>
      <ul className="space-y-3 max-h-80 overflow-y-auto">
        {sources.map(source => (
          <li key={source.id}>
            <span className="font-semibold text-slate-200">[{source.id}] {source.title}</span>
            <p>{source.source}</p>
            {source.url.startsWith('https://') && (
              <a href={source.url} target="_blank" rel="noreferrer" className="text-blue-400 underline">Original source</a>
            )}
            <p className="whitespace-pre-line mt-1">{source.text}</p>
          </li>
        ))}
      </ul>
    </details>
  );
}
