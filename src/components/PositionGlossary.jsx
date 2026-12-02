import React, { useState } from 'react';
import { ArrowLeft, BookOpen } from 'lucide-react';

const UNIT_BADGE_STYLES = {
  Offense: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  Defense: 'bg-red-500/15 text-red-300 border-red-500/30',
  'Special Teams': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
};

const UNIT_OPTIONS = ['All', 'Offense', 'Defense', 'Special Teams'];

const POSITIONS = [
  {
    abbr: 'QB',
    name: 'Quarterback',
    unit: 'Offense',
    description:
      'The leader of the offense who receives the snap, directs plays, and passes or hands off the football.',
  },
  {
    abbr: 'RB',
    name: 'Running back',
    unit: 'Offense',
    description:
      'Typically stands behind or next to the quarterback. Their job is to run, catch, or block, as needed by the play design.',
  },
  {
    abbr: 'WR',
    name: 'Wide Receiver',
    unit: 'Offense',
    description:
      'An offensive player who lines up between the offensive line and the sideline. They specialize in running routes and catching passes from the quarterback. They can also block defenders on run plays.',
  },
  {
    abbr: 'TE',
    name: 'Tight End',
    unit: 'Offense',
    description:
      'A hybrid player who provides an excellent combination of pass-catching and blocking. Larger than a wide receiver, smaller than an offensive lineman.',
  },
  {
    abbr: 'OL',
    name: 'Offensive Lineman',
    unit: 'Offense',
    description:
      'A player who plays directly on the line of scrimmage (where the ball is snapped to begin a play). Their primary job is to block for the quarterback on passing plays and for the running back on run plays. There are typically five offensive linemen. The two on the outside are the Right and Left Tackles. The next two inner linemen are the Right and Left Guards. The lineman in the middle, the one who snaps the ball to begin a play, is the Center.',
  },
  {
    abbr: 'DL',
    name: 'Defensive Lineman',
    unit: 'Defense',
    description:
      'A defensive player who plays directly on the line of scrimmage. They attempt to get past the offensive line as they try to tackle the quarterback on a passing play or the running back on a running play. Defensive linemen on the outside of the line are the Defensive Ends, and the linemen in the middle of the line are the Defensive Tackles.',
  },
  {
    abbr: 'DB',
    name: 'Defensive Back',
    unit: 'Defense',
    description:
      'A quick, athletic defender whose primary goal is to guard the wide receivers and prevent them from catching passes. Safeties are also included within this category. Safeties tend to be the last line of defense, and they provide extra help for defensive backs and linebackers.',
  },
  {
    abbr: 'LB',
    name: 'Linebacker',
    unit: 'Defense',
    description:
      'A hybrid defensive player that stands behind the defensive linemen. They are responsible for defending passes (particularly against tight ends), stopping the run, and blitzing the quarterback. Some linebackers will also line up as part of the defensive line and take part in normal 4-man quarterback rushes (non-blitzes)',
  },
  {
    abbr: 'K',
    name: 'Kicker',
    unit: 'Special Teams',
    description:
      'A special teams player who is tasked with kickoffs, extra points after touchdowns, and field goals.',
  },
  {
    abbr: 'P',
    name: 'Punter',
    unit: 'Special Teams',
    description:
      'A special teams player who is tasked with punting the ball to the other team when it is fourth down and the team is not electing to kick a field goal or go for the first down.',
  },
  {
    abbr: 'LS',
    name: 'Long Snapper',
    unit: 'Special Teams',
    description:
      'The player responsible for snapping the ball on extra points, field goals, and punts.',
  },

];

export default function PositionGlossary({ onBack }) {
  const [selectedUnit, setSelectedUnit] = useState('All');

  const safePositions = Array.isArray(POSITIONS)
    ? POSITIONS.filter((pos) => pos && typeof pos === 'object')
    : [];

  const visiblePositions =
    selectedUnit === 'All'
      ? safePositions
      : safePositions.filter((pos) => pos.unit === selectedUnit);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100 flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-blue-400" />
            NFL Position Glossary
          </h2>
          <p className="text-sm text-slate-400">
            Quick reference for player position abbreviations used in trade rosters.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="unit-filter" className="text-xs uppercase tracking-wider text-slate-400">
            Unit
          </label>
          <select
            id="unit-filter"
            value={selectedUnit}
            onChange={(e) => setSelectedUnit(e.target.value)}
            className="bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-sm font-semibold px-3.5 py-2 rounded-xl transition-all cursor-pointer focus:outline-none focus:border-blue-500"
          >
            {UNIT_OPTIONS.map((unit) => (
              <option key={unit} value={unit}>
                {unit === 'All' ? 'All Positions' : unit}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={onBack}
            id="back-to-simulator"
            className="flex items-center gap-2 bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-sm font-semibold px-4 py-2 rounded-xl transition-all cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Trade Simulator
          </button>
        </div>
      </div>

      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-900/80 border-b border-slate-700 text-xs uppercase tracking-wider text-slate-400">
                <th className="py-3.5 px-4 font-semibold w-24">Abbr.</th>
                <th className="py-3.5 px-4 font-semibold w-48">Position</th>
                <th className="py-3.5 px-4 font-semibold w-32">Unit</th>
                <th className="py-3.5 px-4 font-semibold">Role Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-700/70 text-sm">
              {visiblePositions.length > 0 ? (
                visiblePositions.map((pos, index) => (
                  <tr
                    key={`${pos.unit || 'unit'}-${pos.abbr || 'pos'}-${index}`}
                    className="hover:bg-slate-700/30 transition-colors"
                  >
                    <td className="py-3.5 px-4">
                      <span
                        className={`inline-block font-mono font-bold text-xs px-2.5 py-1 rounded-md border ${
                          UNIT_BADGE_STYLES[pos.unit] ||
                          'bg-slate-700/50 text-slate-300 border-slate-600'
                        }`}
                      >
                        {pos.abbr}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 font-semibold text-slate-100">
                      {pos.name}
                    </td>
                    <td className="py-3.5 px-4 text-slate-300">{pos.unit}</td>
                    <td className="py-3.5 px-4 text-slate-300 leading-relaxed">
                      {pos.description}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={4} className="py-8 px-4 text-center text-slate-400">
                    No positions added for {selectedUnit} yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}