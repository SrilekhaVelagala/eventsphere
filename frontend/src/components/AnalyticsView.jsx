import React, { useState, useEffect } from 'react';
import { API_BASE_URL } from '../config';
import { apiFetch, errText, formatINR } from '../utils/api';
import { daysFromTodayISO } from '../utils/date';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer
} from 'recharts';
import {
  Calendar,
  Filter,
  TrendingUp,
  TrendingDown,
  Users,
  CheckCircle2,
  Clock,
  Wallet,
  Building,
  RefreshCw,
  AlertTriangle,
  Award
} from 'lucide-react';

const DONUT_COLORS = ['#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4'];
const BUDGET_COLORS = ['#2563eb', '#f59e0b', '#10b981'];

export default function AnalyticsView({ user }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [dashboard, setDashboard] = useState(null);

  // Filters state
  const [periodPreset, setPeriodPreset] = useState('6M');
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');
  const [selectedEventId, setSelectedEventId] = useState('');
  const [eventsList, setEventsList] = useState([]);

  // Calculate ISO date string offsets relative to local today (including upcoming horizon)
  const getPresetDates = (preset) => {
    if (preset === '7D') {
      return { from: daysFromTodayISO(-7), to: daysFromTodayISO(7) };
    }
    if (preset === '30D') {
      return { from: daysFromTodayISO(-30), to: daysFromTodayISO(30) };
    }
    if (preset === '90D') {
      return { from: daysFromTodayISO(-90), to: daysFromTodayISO(90) };
    }
    if (preset === '6M') {
      return { from: daysFromTodayISO(-180), to: daysFromTodayISO(180) };
    }
    if (preset === '12M') {
      return { from: daysFromTodayISO(-365), to: daysFromTodayISO(180) };
    }
    if (preset === 'All') {
      return { from: '2020-01-01', to: '2030-12-31' };
    }
    return { from: '', to: '' };
  };

  // Load events list for the filter dropdown
  useEffect(() => {
    async function loadEvents() {
      try {
        const res = await apiFetch(`${API_BASE_URL}/api/events`);
        if (res.ok) {
          const data = await res.json();
          setEventsList(Array.isArray(data) ? data : []);
        }
      } catch (err) {
        console.error('Failed to load events list:', err);
      }
    }
    loadEvents();
  }, []);

  // Fetch dashboard data
  const fetchDashboard = async (bypassCache = false) => {
    setLoading(true);
    setError(null);
    try {
      let fromStr = '';
      let toStr = '';

      if (periodPreset === 'custom') {
        fromStr = customFrom;
        toStr = customTo;
      } else {
        const p = getPresetDates(periodPreset);
        fromStr = p.from;
        toStr = p.to;
      }

      const params = new URLSearchParams();
      if (fromStr) params.append('from', fromStr);
      if (toStr) params.append('to', toStr);
      if (selectedEventId) params.append('event_id', selectedEventId);
      if (bypassCache) params.append('no_cache', 'true');

      const url = `${API_BASE_URL}/api/analytics/dashboard?${params.toString()}`;
      const res = await apiFetch(url);

      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errText(errJson.detail, 'Failed to fetch analytics dashboard.'));
      }

      const data = await res.json();
      setDashboard(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (periodPreset !== 'custom') {
      fetchDashboard();
    }
  }, [periodPreset, selectedEventId]);

  const handleApplyCustom = (e) => {
    e.preventDefault();
    if (customFrom && customTo && customFrom > customTo) {
      setError('Start date must be before or equal to end date.');
      return;
    }
    fetchDashboard();
  };

  const cards = dashboard?.cards || {};

  const renderChangePill = (change) => {
    if (change === null || change === undefined) {
      return <span className="text-slate-600 text-xs">No prior data</span>;
    }
    const isPos = change > 0;
    const isZero = change === 0;
    return (
      <span
        className={`inline-flex items-center gap-0.5 text-xs font-semibold px-2 py-0.5 rounded-full ${
          isPos
            ? 'bg-emerald-50 text-emerald-700'
            : isZero
            ? 'bg-slate-100 text-slate-600'
            : 'bg-rose-50 text-rose-700'
        }`}
      >
        {isPos ? <TrendingUp size={12} /> : !isZero ? <TrendingDown size={12} /> : null}
        {isPos ? `+${change}%` : `${change}%`}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header & Filter Controls */}
      <div className="bg-white p-4 sm:p-5 rounded-xl border border-slate-200 shadow-2xs space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-800 tracking-tight">
              Analytics Dashboard
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
              Monitor event performance, attendance dynamics, and budget utilization.
            </p>
          </div>
          <button
            onClick={() => fetchDashboard(true)}
            disabled={loading}
            className="self-start md:self-auto flex items-center gap-2 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-sm font-medium rounded-lg transition-colors cursor-pointer min-h-[40px]"
          >
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
            <span>Refresh</span>
          </button>
        </div>

        {/* Filter Toolbar */}
        <div className="flex flex-wrap items-center gap-3 pt-3 border-t border-slate-100">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-500 uppercase tracking-wider">
            <Filter size={14} />
            <span>Range:</span>
          </div>

          {/* Presets */}
          <div className="inline-flex flex-wrap p-1 bg-slate-100 rounded-lg text-xs font-medium">
            {['7D', '30D', '90D', '6M', '12M', 'All', 'custom'].map((preset) => (
              <button
                key={preset}
                onClick={() => setPeriodPreset(preset)}
                className={`px-3 py-1.5 rounded-md transition-all cursor-pointer min-h-[40px] flex items-center justify-center ${
                  periodPreset === preset
                    ? 'bg-white text-blue-600 font-bold shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {preset === 'custom' ? 'Custom' : preset}
              </button>
            ))}
          </div>

          {/* Event Filter */}
          <div className="flex items-center gap-2 min-w-[200px] flex-1 sm:flex-initial">
            <select
              aria-label="Filter analytics by event"
              value={selectedEventId}
              onChange={(e) => setSelectedEventId(e.target.value)}
              className="w-full text-base sm:text-sm bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-700 focus:outline-hidden focus:ring-2 focus:ring-blue-500 min-h-[40px]"
            >
              <option value="">All Events</option>
              {eventsList.map((ev) => (
                <option key={ev.id} value={ev.id}>
                  {ev.name} ({ev.date})
                </option>
              ))}
            </select>
          </div>

          {/* Custom Date Inputs */}
          {periodPreset === 'custom' && (
            <form onSubmit={handleApplyCustom} className="flex flex-wrap items-center gap-2">
              <input
                type="date"
                value={customFrom}
                onChange={(e) => setCustomFrom(e.target.value)}
                className="text-base sm:text-sm border border-slate-300 rounded-lg px-2.5 py-1.5 text-slate-700 min-h-[40px]"
                required
              />
              <span className="text-slate-400 text-xs">to</span>
              <input
                type="date"
                value={customTo}
                onChange={(e) => setCustomTo(e.target.value)}
                className="text-base sm:text-sm border border-slate-300 rounded-lg px-2.5 py-1.5 text-slate-700 min-h-[40px]"
                required
              />
              <button
                type="submit"
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg shadow-xs transition-colors cursor-pointer min-h-[40px]"
              >
                Apply
              </button>
            </form>
          )}
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm flex items-start gap-3">
          <AlertTriangle size={18} className="shrink-0 mt-0.5 text-rose-600" />
          <div className="flex-1">
            <p className="font-semibold">Unable to load analytics</p>
            <p className="text-xs text-rose-700 mt-0.5">{error}</p>
          </div>
          <button
            onClick={fetchDashboard}
            className="text-xs font-bold text-rose-700 hover:text-rose-900 underline"
          >
            Retry
          </button>
        </div>
      )}

      {/* Loading Skeleton */}
      {loading && !dashboard && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 animate-pulse">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 bg-slate-200 rounded-xl" />
          ))}
        </div>
      )}

      {/* Main Analytics Content */}
      {dashboard && (
        <>
          {/* Top Metric Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Card 1: Total Events */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider">Total Events</span>
                <Calendar size={18} className="text-blue-600" />
              </div>
              <div className="text-2xl sm:text-3xl font-extrabold text-slate-800">
                {cards.total_events?.value ?? 0}
              </div>
              <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
                <span>vs previous period</span>
                {renderChangePill(cards.total_events?.change_percent)}
              </div>
            </div>

            {/* Card 2: Registered Attendees */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider">Registered Attendees</span>
                <Users size={18} className="text-emerald-600" />
              </div>
              <div className="text-2xl sm:text-3xl font-extrabold text-slate-800">
                {cards.registered_attendees?.value ?? 0}
              </div>
              <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
                <span>vs previous period</span>
                {renderChangePill(cards.registered_attendees?.change_percent)}
              </div>
            </div>

            {/* Card 3: Completed Events */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider">Completed Events</span>
                <CheckCircle2 size={18} className="text-indigo-600" />
              </div>
              <div className="text-2xl sm:text-3xl font-extrabold text-slate-800">
                {cards.completed_events?.value ?? 0}
              </div>
              <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
                <span>vs previous period</span>
                {renderChangePill(cards.completed_events?.change_percent)}
              </div>
            </div>

            {/* Card 4: Total Budget */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs">
              <div className="flex items-center justify-between text-slate-500 mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider">Total Budget</span>
                <Wallet size={18} className="text-amber-600" />
              </div>
              <div className="text-2xl sm:text-3xl font-extrabold text-slate-800">
                {formatINR(cards.total_budget?.value)}
              </div>
              <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
                <span>vs previous period</span>
                {renderChangePill(cards.total_budget?.change_percent)}
              </div>
            </div>
          </div>

          {/* Secondary Stats Row */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-white p-4 rounded-xl border border-slate-200 shadow-2xs text-center">
            <div>
              <div className="text-xs text-slate-600 font-medium">Attendance Rate</div>
              <div className="text-lg font-bold text-slate-800 mt-0.5">
                {cards.attendance_rate?.value ?? 0}%
              </div>
              <div className="text-[11px] text-slate-600">{cards.checked_in?.value ?? 0} checked in</div>
            </div>
            <div>
              <div className="text-xs text-slate-600 font-medium">Budget Utilized</div>
              <div className="text-lg font-bold text-slate-800 mt-0.5">
                {cards.utilization_percent?.value ?? 0}%
              </div>
              <div className="text-[11px] text-slate-600">{formatINR(cards.approved_expenses?.value)} used</div>
            </div>
            <div>
              <div className="text-xs text-slate-600 font-medium">Remaining Budget</div>
              <div className="text-lg font-bold text-emerald-700 mt-0.5">
                {formatINR(cards.remaining_budget?.value)}
              </div>
              <div className="text-[11px] text-slate-600">{formatINR(cards.pending_expenses?.value)} pending</div>
            </div>
            <div>
              <div className="text-xs text-slate-600 font-medium">Sponsorship Total</div>
              <div className="text-lg font-bold text-purple-700 mt-0.5">
                {formatINR(cards.sponsorship_total?.value)}
              </div>
              <div className="text-[11px] text-slate-600">Total sponsorships</div>
            </div>
          </div>

          {/* Charts Row 1: Event Statistics Bar Chart & Registrations Trend */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Event Statistics Bar Chart */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex flex-col">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-base font-bold text-slate-800">Event Statistics</h2>
                  <p className="text-xs text-slate-600">Created, completed and upcoming events per month</p>
                </div>
              </div>
              <div className="h-64 sm:h-72 w-full">
                {dashboard.events_timeline && dashboard.events_timeline.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%" minHeight={256}>
                    <BarChart data={dashboard.events_timeline} margin={{ top: 10, right: 12, left: 0, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748b' }} angle={-25} textAnchor="end" />
                      <YAxis tick={{ fontSize: 11, fill: '#64748b' }} allowDecimals={false} />
                      <Tooltip contentStyle={{ backgroundColor: '#ffffff', borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: '12px' }} />
                      <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
                      <Bar dataKey="created" name="Created" fill="#2563eb" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="completed" name="Completed" fill="#10b981" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="upcoming" name="Upcoming" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-slate-600 text-xs">
                    No timeline data available for selected period.
                  </div>
                )}
              </div>
            </div>

            {/* Registrations & Check-ins Trend Line Chart */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex flex-col">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-base font-bold text-slate-800">Attendee Registration Trend</h2>
                  <p className="text-xs text-slate-600">Registrations, check-ins, and cancellations over time</p>
                </div>
              </div>
              <div className="h-64 sm:h-72 w-full">
                {dashboard.registrations_trend && dashboard.registrations_trend.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%" minHeight={256}>
                    <LineChart data={dashboard.registrations_trend} margin={{ top: 10, right: 12, left: 0, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                      <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#64748b' }} angle={-25} textAnchor="end" />
                      <YAxis tick={{ fontSize: 11, fill: '#64748b' }} allowDecimals={false} />
                      <Tooltip contentStyle={{ backgroundColor: '#ffffff', borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: '12px' }} />
                      <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
                      <Line type="monotone" dataKey="registrations" name="Registrations" stroke="#2563eb" strokeWidth={2} dot={{ r: 3 }} />
                      <Line type="monotone" dataKey="check_ins" name="Check-ins" stroke="#10b981" strokeWidth={2} dot={{ r: 3 }} />
                      <Line type="monotone" dataKey="cancellations" name="Cancellations" stroke="#ef4444" strokeWidth={1.5} strokeDasharray="3 3" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-slate-600 text-xs">
                    No registration trend data for selected period.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Charts Row 2: Budget Donut & Category Donut */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Budget Utilization Donut */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <h2 className="text-base font-bold text-slate-800">Budget Utilization</h2>
                  <p className="text-xs text-slate-600">Used vs pending vs remaining funds</p>
                </div>
              </div>
              <div className="h-64 sm:h-72 w-full relative flex items-center justify-center">
                {dashboard.budget_utilization?.total_budget > 0 ? (
                  <>
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={[
                            { name: 'Used', value: dashboard.budget_utilization.used || 0 },
                            { name: 'Pending', value: dashboard.budget_utilization.pending || 0 },
                            { name: 'Remaining', value: dashboard.budget_utilization.remaining || 0 }
                          ]}
                          cx="50%"
                          cy="50%"
                          innerRadius={65}
                          outerRadius={95}
                          paddingAngle={3}
                          dataKey="value"
                        >
                          {BUDGET_COLORS.map((color, index) => (
                            <Cell key={`cell-${index}`} fill={color} />
                          ))}
                        </Pie>
                        <Tooltip
                          formatter={(val) => formatINR(val)}
                          contentStyle={{ backgroundColor: '#ffffff', borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: '12px' }}
                        />
                        <Legend wrapperStyle={{ fontSize: '12px' }} />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none pb-7">
                      <span className="text-2xl font-black text-slate-800">
                        {dashboard.budget_utilization.percent ?? 0}%
                      </span>
                      <span className="text-[11px] font-semibold text-slate-600 uppercase tracking-wider">
                        Utilized
                      </span>
                    </div>
                  </>
                ) : (
                  <div className="text-slate-600 text-xs">No budget data allocated in this period.</div>
                )}
              </div>
            </div>

            {/* Event Category Distribution Donut */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <h2 className="text-base font-bold text-slate-800">Event Categories</h2>
                  <p className="text-xs text-slate-600">Share of events across categories</p>
                </div>
              </div>
              <div className="h-64 sm:h-72 w-full">
                {dashboard.category_distribution && dashboard.category_distribution.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%" minHeight={256}>
                    <PieChart>
                      <Pie
                        data={dashboard.category_distribution}
                        cx="50%"
                        cy="50%"
                        innerRadius={55}
                        outerRadius={85}
                        paddingAngle={2}
                        dataKey="events"
                        nameKey="category"
                      >
                        {dashboard.category_distribution.map((entry, index) => (
                          <Cell key={`cat-${index}`} fill={DONUT_COLORS[index % DONUT_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={{ backgroundColor: '#ffffff', borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: '12px' }} />
                      <Legend wrapperStyle={{ fontSize: '12px' }} />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-slate-600 text-xs">
                    No categories available for selected period.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Upcoming Events List */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden">
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-800">Upcoming Events</h2>
                <p className="text-xs text-slate-600">Next scheduled events with registration progress</p>
              </div>
            </div>

            <div className="overflow-x-auto w-full" tabIndex={0} role="region" aria-label="Upcoming events table">
              <table className="w-full text-left text-xs sm:text-sm">
                <thead className="bg-slate-50 border-b border-slate-100 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3 px-4">Event Name</th>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4">Category</th>
                    <th className="py-3 px-4">Venue</th>
                    <th className="py-3 px-4">Registered / Expected</th>
                    <th className="py-3 px-4">Fill %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {dashboard.upcoming_events && dashboard.upcoming_events.length > 0 ? (
                    dashboard.upcoming_events.map((ev) => {
                      const fillPct = ev.expected > 0 ? Math.round((ev.registered / ev.expected) * 100) : 0;
                      return (
                        <tr key={ev.id} className="hover:bg-slate-50/50 transition-colors">
                          <td className="py-3.5 px-4 font-semibold text-slate-900">{ev.name}</td>
                          <td className="py-3.5 px-4 text-slate-500 font-mono text-xs">{ev.date}</td>
                          <td className="py-3.5 px-4">
                            <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700">
                              {ev.category}
                            </span>
                          </td>
                          <td className="py-3.5 px-4 text-slate-600">{ev.venue}</td>
                          <td className="py-3.5 px-4 font-mono text-xs">
                            {ev.registered} / {ev.expected}
                          </td>
                          <td className="py-3.5 px-4">
                            <div className="flex items-center gap-2">
                              <div className="w-16 bg-slate-100 rounded-full h-1.5 overflow-hidden">
                                <div
                                  className="bg-blue-600 h-1.5 rounded-full"
                                  style={{ width: `${Math.min(100, fillPct)}%` }}
                                />
                              </div>
                              <span className="text-xs font-semibold text-slate-600">{fillPct}%</span>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-400 text-xs">
                        No upcoming events scheduled.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
