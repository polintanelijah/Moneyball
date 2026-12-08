import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Lightbulb } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import EvidenceSources from './EvidenceSources';
import { readTradeStream } from '../utils/tradeStream';
import { formatGap } from '../utils/needs';

const GAP_STYLES = {
  positive: 'text-red-400',
  negative: 'text-emerald-400',
  zero: 'text-slate-300',
};

function gapStyle(gap) {
  if (gap > 0) return GAP_STYLES.positive;
  if (gap < 0) return GAP_STYLES.negative;
  return GAP_STYLES.zero;
}

export default function TradeIdeas({ teams, disabled, hidden = false, onBack }) {
  const [teamId, setTeamId] = useState('');
  const [needs, setNeeds] = useState(null);
  const [needsError, setNeedsError] = useState('');
  const [ideas, setIdeas] = useState(null);
  const [loading, setLoading] = useState(false);
  const needsController = useRef(null);
  const ideasController = useRef(null);

  useEffect(() => () => {
    needsController.current?.abort();
    ideasController.current?.abort();
  }, []);

  const handleSelectTeam = async (event) => {
    const id = event.target.value;
    needsController.current?.abort();
    ideasController.current?.abort();
    setTeamId(id);
    setNeeds(null);
    setNeedsError('');
    setIdeas(null);
    setLoading(false);
    if (!id) return;

    const controller = new AbortController();
    needsController.current = controller;
    try {
      const response = await fetch(`/api/needs/${encodeURIComponent(id)}`, { signal: controller.signal });
      if (!response.ok) throw new Error('Could not load roster needs for that team.');
      const data = await response.json();
      if (controller.signal.aborted) return;
      setNeeds(data.needs);
    } catch (error) {
      if (controller.signal.aborted) return;
      setNeedsError(error instanceof TypeError
        ? 'Could not reach the FastAPI backend. Make sure it is running on port 8000.'
        : error.message);
    }
  };

  const handleGetIdeas = async () => {
    if (!teamId || loading) return;
    ideasController.current?.abort();
    const controller = new AbortController();
    ideasController.current = controller;
    setLoading(true);
    setIdeas(null);

    try {
      const response = await fetch('/api/suggest', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ teamId }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Trade ideas failed.');
      }

      setIdeas({ status: 'Streaming', text: '' });
      await readTradeStream(response.body, (content) => {
        if (controller.signal.aborted) return;
        setIdeas(previous => ({ ...previous, status: 'Streaming', text: previous.text + content }));
      }, (event) => {
        if (controller.signal.aborted) return;
        setIdeas(previous => previous && ({ ...previous, sources: event.sources, indexedAt: event.indexedAt }));
      });
      if (controller.signal.aborted) return;
      setIdeas(previous => ({ ...previous, status: 'Complete' }));
    } catch (error) {
      if (controller.signal.aborted) return;
      const message = error instanceof TypeError
        ? 'Could not reach the FastAPI backend. Make sure it is running on port 8000.'
        : error.message;
      setIdeas(previous => ({
        ...previous,
        status: 'Error',
        text: previous?.text ? `${previous.text}\n\n**Ideas stopped:** ${message}` : message,
      }));
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  const statusStyle = ideas?.status === 'Error'
    ? 'bg-red-500/20 text-red-400 border-red-500/30'
    : ideas?.status === 'Streaming'
      ? 'bg-blue-500/20 text-blue-400 border-blue-500/30'
      : 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30';

  return (
    <section hidden={hidden} className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-slate-100 flex items-center gap-2">
          <Lightbulb className="w-5 h-5 text-blue-500" /> Trade Ideas
        </h2>
        <button
          type="button"
          id="ideas-back"
          onClick={onBack}
          className="flex items-center gap-2 text-sm font-semibold px-4 py-2 rounded-xl border transition-all cursor-pointer bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Simulator
        </button>
      </div>

      <div className="space-y-2">
        <label htmlFor="ideas-team" className="block text-xs uppercase tracking-wider text-slate-400">Team</label>
        <select
          id="ideas-team"
          value={teamId}
          onChange={handleSelectTeam}
          disabled={disabled}
          className="w-full md:w-80 bg-slate-800 border border-slate-700 rounded-xl px-4 py-2 text-slate-100 disabled:text-slate-600"
        >
          <option value="">-- Select Team --</option>
          {teams.map(team => <option key={team.id} value={team.id}>{team.name}</option>)}
        </select>
      </div>

      {needsError && <p role="alert" className="text-sm text-red-400">{needsError}</p>}

      {needs && (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 shadow-xl space-y-3">
          <table id="needs-table" className="w-full text-sm text-left">
            <thead>
              <tr className="text-xs uppercase tracking-wider text-slate-400 border-b border-slate-700">
                <th className="py-2 pr-4">Position</th>
                <th className="py-2 pr-4">Team</th>
                <th className="py-2 pr-4">League avg</th>
                <th className="py-2">Gap</th>
              </tr>
            </thead>
            <tbody>
              {needs.map(need => (
                <tr key={need.position} className="border-b border-slate-700/50 text-slate-300">
                  <td className="py-2 pr-4 font-semibold text-slate-100">{need.position}</td>
                  <td className="py-2 pr-4">{need.teamCount}</td>
                  <td className="py-2 pr-4">{need.leagueAverage.toFixed(1)}</td>
                  <td className={`py-2 font-semibold ${gapStyle(need.gap)}`}>{formatGap(need.gap)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="text-xs text-slate-400">Need is based on roster depth, not player quality.</p>
        </div>
      )}

      <div className="flex justify-center">
        <button
          type="button"
          id="get-ideas"
          disabled={!teamId || !needs || loading}
          onClick={handleGetIdeas}
          className="flex items-center gap-2 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-800 disabled:text-slate-600 text-white font-semibold px-6 py-3 rounded-xl transition-all shadow-lg cursor-pointer disabled:cursor-not-allowed"
        >
          <Lightbulb className="w-5 h-5" />
          {loading ? 'Finding Ideas...' : 'Get Trade Ideas'}
        </button>
      </div>

      {ideas && (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 shadow-xl space-y-3">
          <div className="flex items-center gap-2">
            <span className="text-xs uppercase tracking-wider text-slate-400">Ideas:</span>
            <span id="ideas-status" className={`text-xs font-bold px-2.5 py-1 rounded-full border ${statusStyle}`}>
              {ideas.status}
            </span>
          </div>
          <div id="ideas-output" className="text-slate-300 text-sm leading-relaxed [&_h1]:font-bold [&_h2]:font-bold [&_h3]:font-bold [&_h3]:mt-4 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_p]:my-2">
            {ideas.text
              ? <ReactMarkdown>{ideas.text}</ReactMarkdown>
              : <p className="text-slate-400 italic">Waiting for the first token...</p>}
          </div>
          <EvidenceSources sources={ideas.sources} indexedAt={ideas.indexedAt} />
        </div>
      )}
    </section>
  );
}
