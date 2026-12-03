import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, Search, UserMinus, X } from 'lucide-react';
import { formatPick, sumPickValue } from '../utils/picks';

export default function TeamPanel({
  label,
  teams,
  selectedTeamId,
  onSelectTeam,
  availablePlayers,
  selectedPlayers,
  onAddPlayer,
  onRemovePlayer,
  incomingPlayers,
  availablePicks,
  selectedPicks,
  onAddPick,
  onRemovePick,
  incomingPicks,
  disabled
}) {
  const panelId = label.toLowerCase().replace(' ', '-');
  const currentTeam = teams.find(t => t.id === selectedTeamId);
  const currentCap = currentTeam?.capSpace;

  const [searchQuery, setSearchQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const pickerRef = useRef(null);

  const [playerQuery, setPlayerQuery] = useState('');
  const [isPlayerOpen, setIsPlayerOpen] = useState(false);
  const playerPickerRef = useRef(null);

  useEffect(() => {
    setSearchQuery(currentTeam ? currentTeam.name : '');
  }, [selectedTeamId, currentTeam]);

  useEffect(() => {
    setPlayerQuery('');
    setIsPlayerOpen(false);
  }, [selectedTeamId]);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (pickerRef.current && !pickerRef.current.contains(event.target)) {
        setIsOpen(false);
        setSearchQuery(currentTeam ? currentTeam.name : '');
      }
      if (playerPickerRef.current && !playerPickerRef.current.contains(event.target)) {
        setIsPlayerOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [currentTeam]);

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const isShowingSelectedTeamName = currentTeam && searchQuery.trim() === currentTeam.name;

  const filteredTeams = !normalizedQuery || isShowingSelectedTeamName
    ? teams
    : teams.filter((t) => {
        const nameMatch = t.name?.toLowerCase().includes(normalizedQuery);
        const abbrMatch = t.abbreviation?.toLowerCase().includes(normalizedQuery);
        const cityMatch = t.city?.toLowerCase().includes(normalizedQuery);
        return Boolean(nameMatch || abbrMatch || cityMatch);
      });

  const normalizedPlayerQuery = playerQuery.trim().toLowerCase();
  const filteredPlayers = !normalizedPlayerQuery
    ? availablePlayers
    : availablePlayers.filter((p) => {
        const nameMatch = p.name?.toLowerCase().includes(normalizedPlayerQuery);
        const posMatch = p.position?.toLowerCase().includes(normalizedPlayerQuery);
        return Boolean(nameMatch || posMatch);
      });

  const handleChooseTeam = (team) => {
    onSelectTeam(team.id);
    setSearchQuery(team.name);
    setIsOpen(false);
  };

  const handleClearTeam = () => {
    setSearchQuery('');
    setIsOpen(true);
    if (selectedTeamId) {
      onSelectTeam('');
    }
  };

  const handleChoosePlayer = (player) => {
    onAddPlayer(player);
    setPlayerQuery('');
    setIsPlayerOpen(false);
  };

  const knownPlayerCaps = [...selectedPlayers, ...incomingPlayers].every(p => p.capHit != null);
  const outgoingCap = selectedPlayers.reduce((acc, p) => acc + p.capHit, 0);
  const incomingCap = incomingPlayers.reduce((acc, p) => acc + p.capHit, 0);
  const projectedCap = currentCap != null && knownPlayerCaps ? currentCap - incomingCap + outgoingCap : null;
  const capDelta = knownPlayerCaps ? outgoingCap - incomingCap : null;

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 flex flex-col justify-between shadow-lg">
      <div>
        <div className="flex justify-between items-center mb-4">
          <h2 id={`${panelId}-heading`} className="text-xl font-bold text-slate-200">{label}</h2>
          {currentTeam && (
            <span className="text-xs bg-slate-700 text-slate-300 px-2.5 py-1 rounded-full font-mono">
              Cap: {currentCap == null ? 'Unavailable' : `$${(currentCap / 1e6).toFixed(2)}M`}
            </span>
          )}
        </div>

        {/* Searchable Team Combobox */}
        <div className="mb-4 relative" ref={pickerRef}>
          <label htmlFor={`${panelId}-team`} className="block text-xs text-slate-400 mb-1">
            Search or Select Franchise
          </label>
          <div className="relative flex items-center">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 pointer-events-none" />
            <input
              id={`${panelId}-team`}
              type="text"
              role="combobox"
              aria-expanded={isOpen}
              aria-controls={`${panelId}-team-listbox`}
              autoComplete="off"
              value={searchQuery}
              disabled={disabled}
              placeholder="Type a team name to search..."
              onFocus={() => {
                if (!disabled) setIsOpen(true);
              }}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setIsOpen(true);
                if (e.target.value === '' && selectedTeamId) {
                  onSelectTeam('');
                }
              }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') {
                  setIsOpen(false);
                  setSearchQuery(currentTeam ? currentTeam.name : '');
                } else if (e.key === 'Enter' && isOpen && filteredTeams.length > 0) {
                  e.preventDefault();
                  handleChooseTeam(filteredTeams[0]);
                }
              }}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 rounded-lg pl-9 pr-14 py-2.5 text-sm focus:ring-2 focus:ring-blue-500 outline-none disabled:opacity-50"
            />
            <div className="absolute right-2 flex items-center gap-1">
              {(searchQuery || selectedTeamId) && !disabled && (
                <button
                  type="button"
                  onClick={handleClearTeam}
                  aria-label={`Clear ${label} selection`}
                  title="Clear selection"
                  className="text-slate-400 hover:text-slate-200 p-1 rounded cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
              <button
                type="button"
                disabled={disabled}
                onClick={() => setIsOpen(prev => !prev)}
                aria-label={`Toggle ${label} team list`}
                className="text-slate-400 hover:text-slate-200 p-1 rounded cursor-pointer disabled:opacity-50"
              >
                <ChevronDown className={`w-4 h-4 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
              </button>
            </div>
          </div>

          {isOpen && !disabled && (
            <ul
              id={`${panelId}-team-listbox`}
              role="listbox"
              className="absolute z-20 mt-1 w-full max-h-56 overflow-y-auto bg-slate-900 border border-slate-700 rounded-lg shadow-xl py-1"
            >
              {filteredTeams.length === 0 ? (
                <li className="px-3 py-2 text-sm text-slate-500">
                  No teams match “{searchQuery.trim()}”.
                </li>
              ) : (
                filteredTeams.map((t) => {
                  const isSelected = t.id === selectedTeamId;
                  return (
                    <li key={t.id} role="option" aria-selected={isSelected}>
                      <button
                        type="button"
                        onClick={() => handleChooseTeam(t)}
                        className={`w-full text-left px-3 py-2 text-sm flex items-center justify-between transition-colors cursor-pointer ${
                          isSelected
                            ? 'bg-blue-600/20 text-blue-300 font-semibold'
                            : 'text-slate-200 hover:bg-slate-800'
                        }`}
                      >
                        <span>{t.name}</span>
                        {t.abbreviation && (
                          <span className="text-xs font-mono text-slate-400">{t.abbreviation}</span>
                        )}
                      </button>
                    </li>
                  );
                })
              )}
            </ul>
          )}
        </div>

        {/* Searchable Player Combobox */}
        {selectedTeamId && (
          <div className="mb-4 relative" ref={playerPickerRef}>
            <label htmlFor={`${panelId}-player`} className="block text-xs text-slate-400 mb-1">
              Search or Add Player to Trade
            </label>
            <div className="relative flex items-center">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 pointer-events-none" />
              <input
                id={`${panelId}-player`}
                type="text"
                role="combobox"
                aria-expanded={isPlayerOpen}
                aria-controls={`${panelId}-player-listbox`}
                autoComplete="off"
                value={playerQuery}
                disabled={availablePlayers.length === 0}
                placeholder={
                  availablePlayers.length === 0
                    ? 'No more players available for this team'
                    : 'Type a player name or position (e.g. WR, QB)...'
                }
                onFocus={() => {
                  if (availablePlayers.length > 0) setIsPlayerOpen(true);
                }}
                onChange={(e) => {
                  setPlayerQuery(e.target.value);
                  setIsPlayerOpen(true);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Escape') {
                    setIsPlayerOpen(false);
                  } else if (e.key === 'Enter' && isPlayerOpen && filteredPlayers.length > 0) {
                    e.preventDefault();
                    handleChoosePlayer(filteredPlayers[0]);
                  }
                }}
                className="w-full bg-slate-900 border border-slate-700 text-slate-200 rounded-lg pl-9 pr-14 py-2.5 text-sm focus:ring-2 focus:ring-blue-500 outline-none disabled:opacity-50"
              />
              <div className="absolute right-2 flex items-center gap-1">
                {playerQuery && availablePlayers.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setPlayerQuery('');
                      setIsPlayerOpen(true);
                    }}
                    aria-label={`Clear ${label} player search`}
                    title="Clear search"
                    className="text-slate-400 hover:text-slate-200 p-1 rounded cursor-pointer"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
                <button
                  type="button"
                  disabled={availablePlayers.length === 0}
                  onClick={() => setIsPlayerOpen(prev => !prev)}
                  aria-label={`Toggle ${label} player list`}
                  className="text-slate-400 hover:text-slate-200 p-1 rounded cursor-pointer disabled:opacity-50"
                >
                  <ChevronDown className={`w-4 h-4 transition-transform ${isPlayerOpen ? 'rotate-180' : ''}`} />
                </button>
              </div>
            </div>

            {isPlayerOpen && availablePlayers.length > 0 && (
              <ul
                id={`${panelId}-player-listbox`}
                role="listbox"
                className="absolute z-20 mt-1 w-full max-h-56 overflow-y-auto bg-slate-900 border border-slate-700 rounded-lg shadow-xl py-1"
              >
                {filteredPlayers.length === 0 ? (
                  <li className="px-3 py-2 text-sm text-slate-500">
                    No players match “{playerQuery.trim()}”.
                  </li>
                ) : (
                  filteredPlayers.map((p) => (
                    <li key={p.id} role="option">
                      <button
                        type="button"
                        onClick={() => handleChoosePlayer(p)}
                        className="w-full text-left px-3 py-2 text-sm text-slate-200 hover:bg-slate-800 flex items-center justify-between gap-2 transition-colors cursor-pointer"
                      >
                        <span className="truncate">
                          {p.name}{' '}
                          <span className="text-xs text-slate-400">({p.position})</span>
                        </span>
                        <span className="text-xs font-mono text-slate-400 shrink-0">
                          {p.capHit == null ? 'Cap hit unavailable' : `$${(p.capHit / 1e6).toFixed(2)}M`}
                        </span>
                      </button>
                    </li>
                  ))
                )}
              </ul>
            )}

            {availablePlayers.length === 0 && (
              <p className="text-xs text-slate-500 mt-2">No more players available for this team.</p>
            )}
          </div>
        )}

        {/* Draft Pick Dropdown */}
        {selectedTeamId && (
          <div className="mb-4">
            <label htmlFor={`${panelId}-pick`} className="block text-xs text-slate-400 mb-1">Add Draft Pick</label>
            <select
              id={`${panelId}-pick`}
              defaultValue=""
              onChange={(e) => {
                if (e.target.value) {
                  const pick = availablePicks.find(p => p.id === e.target.value);
                  if (pick) onAddPick(pick);
                  e.target.value = "";
                }
              }}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            >
              <option value="">-- Select Draft Pick --</option>
              {availablePicks.map(p => (
                <option key={p.id} value={p.id}>{formatPick(p)}</option>
              ))}
            </select>
            {availablePicks.length === 0 && <p className="text-xs text-slate-500 mt-2">No more draft picks available for this team.</p>}
          </div>
        )}

        {/* Selected Players List */}
        <div className="mt-4">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
            Sending Assets ({selectedPlayers.length + selectedPicks.length})
          </h3>
          <div className="space-y-2 min-h-[120px] max-h-[200px] overflow-y-auto pr-1">
            {selectedPlayers.length + selectedPicks.length === 0 ? (
              <div className="text-sm text-slate-500 italic p-3 border border-dashed border-slate-700 rounded-lg text-center">
                No players or picks added to trade
              </div>
            ) : (
              selectedPlayers.map(player => (
                <div key={player.id} className="flex justify-between items-center bg-slate-900/80 border border-slate-700/60 p-3 rounded-lg">
                  <div>
                    <p className="text-sm font-semibold text-slate-200">{player.name}</p>
                    <p className="text-xs text-slate-400">{player.position} | Cap Hit: {player.capHit == null ? 'Unavailable' : `$${(player.capHit / 1e6).toFixed(2)}M`}</p>
                  </div>
                  <button
                    onClick={() => onRemovePlayer(player.id)}
                    className="text-slate-500 hover:text-red-400 p-1 transition-colors cursor-pointer"
                    aria-label={`Remove ${player.name} from ${label}`}
                    title="Remove Player"
                  >
                    <UserMinus className="w-4 h-4" />
                  </button>
                </div>
              ))
            )}
            {selectedPicks.map(pick => (
              <div key={pick.id} className="flex justify-between items-center bg-slate-900/80 border border-slate-700/60 p-3 rounded-lg">
                <div>
                  <p className="text-sm font-semibold text-slate-200">{pick.team} {pick.year} Round {pick.round}</p>
                  <p className="text-xs text-slate-400">Draft Pick | proj. #{pick.projectedPick}</p>
                </div>
                <button
                  onClick={() => onRemovePick(pick.id)}
                  className="text-slate-500 hover:text-red-400 p-1 transition-colors cursor-pointer"
                  aria-label={`Remove ${formatPick(pick)} from ${label}`}
                  title="Remove Draft Pick"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Cap Visualizer Footer */}
      {selectedTeamId && (
        <div className="mt-6 pt-4 border-t border-slate-700/80 bg-slate-900/50 -mx-5 -mb-5 p-5 rounded-b-xl">
          <div className="flex justify-between items-center text-sm mb-1">
            <span className="text-slate-400">Projected Cap:</span>
            <span className={`font-mono font-bold ${projectedCap != null && projectedCap < 0 ? 'text-red-400' : 'text-slate-200'}`}>
              {projectedCap == null ? 'Unavailable' : `$${(projectedCap / 1e6).toFixed(2)}M`}
            </span>
          </div>
          <div className="flex justify-between items-center text-xs">
            <span className="text-slate-500">Net Delta:</span>
            <span className={`font-mono ${capDelta == null ? 'text-slate-400' : capDelta >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
              {capDelta == null ? 'Unavailable' : `${capDelta >= 0 ? '+' : ''}$${(capDelta / 1e6).toFixed(2)}M`}
            </span>
          </div>
          <div className="flex justify-between items-center text-xs mt-1">
            <span className="text-slate-500">Draft value:</span>
            <span className="font-mono text-slate-300">
              sends {sumPickValue(selectedPicks)} pts / receives {sumPickValue(incomingPicks)} pts
            </span>
          </div>
        </div>
      )}
    </div>
  );
}