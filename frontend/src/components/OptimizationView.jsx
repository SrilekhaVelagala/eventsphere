import React, { useState, useEffect } from 'react';
import { API_BASE_URL } from '../config';
import { apiFetch, errText, formatINR } from '../utils/api';
import { daysFromTodayISO } from '../utils/date';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from 'recharts';
import {
  Cpu,
  TrendingUp,
  AlertTriangle,
  AlertCircle,
  Info,
  CheckCircle,
  Search,
  Calendar,
  Clock,
  Users,
  Building,
  Box,
  Layers,
  ArrowRight,
  RefreshCw,
  Zap,
  Sliders
} from 'lucide-react';

const COLORS = ['#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4'];

export default function OptimizationView({ user }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [summary, setSummary] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [trend, setTrend] = useState([]);
  const [suggestions, setSuggestions] = useState(null);

  // Recommendation Form State
  const [recDate, setRecDate] = useState(() => daysFromTodayISO(7));
  const [recStartTime, setRecStartTime] = useState('09:00');
  const [recEndTime, setRecEndTime] = useState('17:00');
  const [recAttendees, setRecAttendees] = useState(100);
  const [recResourceName, setRecResourceName] = useState('Projector');
  const [recResourceQty, setRecResourceQty] = useState(2);
  const [recLoading, setRecLoading] = useState(false);
  const [recError, setRecError] = useState(null);
  const [recResult, setRecResult] = useState(null);

  // Assign recommendation to event state
  const [eventsList, setEventsList] = useState([]);
  const [assignEventId, setAssignEventId] = useState('');
  const [assignSuccess, setAssignSuccess] = useState('');
  const [assignLoading, setAssignLoading] = useState(false);

  const fetchOptimizationData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [resSummary, resAlerts, resTrend, resSuggestions, resEvents] = await Promise.all([
        apiFetch(`${API_BASE_URL}/api/optimization/summary`),
        apiFetch(`${API_BASE_URL}/api/optimization/alerts`),
        apiFetch(`${API_BASE_URL}/api/optimization/utilization-trend`),
        apiFetch(`${API_BASE_URL}/api/optimization/suggestions`),
        apiFetch(`${API_BASE_URL}/api/events`)
      ]);

      if (!resSummary.ok) throw new Error(await errText(resSummary, 'Failed to load optimization summary'));
      if (!resAlerts.ok) throw new Error(await errText(resAlerts, 'Failed to load optimization alerts'));
      if (!resTrend.ok) throw new Error(await errText(resTrend, 'Failed to load utilization trend'));
      if (!resSuggestions.ok) throw new Error(await errText(resSuggestions, 'Failed to load suggestions'));

      const dataSummary = await resSummary.json();
      const dataAlerts = await resAlerts.json();
      const dataTrend = await resTrend.json();
      const dataSuggestions = await resSuggestions.json();

      setSummary(dataSummary);
      setAlerts(Array.isArray(dataAlerts) ? dataAlerts : []);
      setTrend(Array.isArray(dataTrend) ? dataTrend : []);
      setSuggestions(dataSuggestions);

      if (resEvents.ok) {
        const eventsData = await resEvents.json();
        setEventsList(Array.isArray(eventsData) ? eventsData : []);
      }
    } catch (err) {
      console.error(err);
      setError(err.message || 'Error loading optimization data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOptimizationData();
  }, []);

  const handleRecommend = async (e) => {
    e.preventDefault();
    setRecLoading(true);
    setRecError(null);
    setRecResult(null);
    setAssignSuccess('');

    try {
      const payload = {
        date: recDate || new Date().toISOString().split('T')[0],
        start_time: recStartTime,
        end_time: recEndTime,
        expected_attendees: parseInt(recAttendees, 10) || 50,
        resources: recResourceName ? [{ name: recResourceName, quantity: parseInt(recResourceQty, 10) || 1 }] : []
      };

      const res = await apiFetch(`${API_BASE_URL}/api/optimization/recommend`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        throw new Error(await errText(res, 'Failed to calculate recommendations'));
      }
      const data = await res.json();
      setRecResult(data);
    } catch (err) {
      setRecError(err.message || 'Recommendation failed');
    } finally {
      setRecLoading(false);
    }
  };

  const handleAssignToEvent = async (venueId) => {
    if (!assignEventId) {
      alert('Please select an event to assign to');
      return;
    }
    setAssignLoading(true);
    setAssignSuccess('');
    try {
      // Update event venue
      const res = await apiFetch(`${API_BASE_URL}/api/events/${assignEventId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ venue_id: venueId })
      });
      if (!res.ok) throw new Error(await errText(res, 'Failed to assign venue to event'));

      setAssignSuccess(`Successfully assigned venue to event #${assignEventId}!`);
      fetchOptimizationData();
    } catch (err) {
      alert(err.message || 'Failed to assign');
    } finally {
      setAssignLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 space-y-6">
        <div className="flex items-center justify-between">
          <div className="h-8 bg-slate-200 rounded w-64 animate-pulse"></div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 bg-slate-100 rounded-xl animate-pulse"></div>
          ))}
        </div>
        <div className="h-72 bg-slate-100 rounded-xl animate-pulse"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 sm:p-6 lg:p-8">
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 sm:p-6 rounded-xl flex items-start gap-3">
          <AlertCircle className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
          <div className="flex-1">
            <h3 className="font-semibold text-lg text-red-900">Optimization Error</h3>
            <p className="text-sm text-red-700 mt-1">{error}</p>
            <button
              onClick={fetchOptimizationData}
              className="mt-4 px-4 py-2.5 min-h-[40px] bg-red-600 text-white font-medium rounded-lg text-sm hover:bg-red-700 cursor-pointer transition-colors"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  const cards = summary?.cards || [];
  const distributionData = cards.map((c) => ({
    name: c.name,
    value: c.allocated_units || c.total_units || 0
  })).filter((d) => d.value > 0);

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 flex items-center gap-2">
            <Cpu className="text-blue-600" size={28} />
            Resource Optimization
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Real-time capacity utilization, conflict detection, and right-sizing intelligence
          </p>
        </div>
        <button
          onClick={fetchOptimizationData}
          className="self-start sm:self-auto inline-flex items-center gap-2 px-4 py-2.5 min-h-[40px] bg-white border border-slate-300 text-slate-700 font-medium rounded-lg text-sm hover:bg-slate-50 cursor-pointer shadow-sm transition-colors"
        >
          <RefreshCw size={16} />
          Refresh Metrics
        </button>
      </div>

      {/* Optimization Result Card */}
      {summary?.optimization_result && (
        <div className="bg-gradient-to-r from-blue-600 to-indigo-700 rounded-xl p-5 sm:p-6 text-white shadow-md">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-white/20 text-white uppercase tracking-wider">
                <Zap size={13} />
                Optimization Engine
              </div>
              <h2 className="text-xl sm:text-2xl font-bold tracking-tight">
                {summary.optimization_result.message || 'Capacity Optimization'}
              </h2>
              <p className="text-blue-100 text-sm max-w-2xl">
                Right-sizing suggestions can improve overall venue and resource utilization by{' '}
                <span className="font-semibold text-white">
                  {summary.optimization_result.improvement_percent}%
                </span>
                .
              </p>
            </div>
            <div className="text-left sm:text-right shrink-0">
              <span className="text-3xl sm:text-4xl font-extrabold">
                +{summary.optimization_result.improvement_percent}%
              </span>
              <p className="text-xs text-blue-200 mt-0.5">Potential Gain</p>
            </div>
          </div>
        </div>
      )}

      {/* Utilization Group Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((card, idx) => {
          const util = card.utilization_percent || 0;
          let barColor = 'bg-blue-600';
          if (util >= 85) barColor = 'bg-amber-500';
          if (util > 95) barColor = 'bg-red-500';

          return (
            <div key={idx} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-slate-600">{card.name}</span>
                <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${
                  util >= 85 ? 'bg-amber-100 text-amber-800' : 'bg-blue-100 text-blue-800'
                }`}>
                  {util}%
                </span>
              </div>
              <div className="text-2xl font-bold text-slate-900">
                {card.allocated_units} <span className="text-sm font-normal text-slate-500">/ {card.total_units} units</span>
              </div>
              <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
                <div
                  className={`h-2 rounded-full transition-all duration-500 ${barColor}`}
                  style={{ width: `${Math.min(util, 100)}%` }}
                ></div>
              </div>
              <p className="text-xs text-slate-600">
                Operating window allocation rate
              </p>
            </div>
          );
        })}
      </div>

      {/* Charts Row: Trend & Donut */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Trend Line Chart */}
        <div className="lg:col-span-2 bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-800 flex items-center gap-2">
              <TrendingUp size={18} className="text-blue-600" />
              Utilization Trend Over Time
            </h3>
            <span className="text-xs text-slate-500">Monthly Category Utilization (%)</span>
          </div>
          {trend.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-slate-600 text-sm">
              No trend data available for the selected period
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trend} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748b' }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: '#64748b' }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#ffffff', borderColor: '#e2e8f0', borderRadius: '8px', fontSize: '12px' }}
                    formatter={(val) => [`${val}%`, '']}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
                  <Line type="monotone" dataKey="venues_utilization" name="Venues" stroke="#2563eb" strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="equipment_utilization" name="Equipment" stroke="#10b981" strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="staff_utilization" name="Staff" stroke="#f59e0b" strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="transport_utilization" name="Transport" stroke="#8b5cf6" strokeWidth={2.5} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Resource Distribution Donut */}
        <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-800 flex items-center gap-2">
              <Layers size={18} className="text-blue-600" />
              Resource Allocation
            </h3>
            <span className="text-xs text-slate-500">Active Units</span>
          </div>
          {distributionData.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-slate-600 text-sm">
              No active allocations
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={distributionData}
                    cx="50%"
                    cy="50%"
                    innerRadius={50}
                    outerRadius={80}
                    paddingAngle={4}
                    dataKey="value"
                  >
                    {distributionData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#ffffff', borderColor: '#e2e8f0', borderRadius: '8px', fontSize: '12px' }}
                    formatter={(val, name) => [`${val} units`, name]}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Alerts Section */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="text-amber-500" size={20} />
            <h3 className="text-base font-semibold text-slate-800">Capacity & Stock Alerts</h3>
          </div>
          <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700">
            {alerts.length} Total Alerts
          </span>
        </div>

        {alerts.length === 0 ? (
          <div className="p-6 text-center text-sm text-slate-500 bg-slate-50 rounded-lg">
            No capacity bottlenecks or stock alerts detected. All systems optimal.
          </div>
        ) : (
          <div className="space-y-2">
            {alerts.map((alert, idx) => {
              let badgeColor = 'bg-blue-100 text-blue-800 border-blue-200';
              let icon = <Info size={18} className="text-blue-600 shrink-0 mt-0.5" />;
              if (alert.severity === 'critical') {
                badgeColor = 'bg-red-50 text-red-800 border-red-200';
                icon = <AlertCircle size={18} className="text-red-600 shrink-0 mt-0.5" />;
              } else if (alert.severity === 'warning') {
                badgeColor = 'bg-amber-50 text-amber-800 border-amber-200';
                icon = <AlertTriangle size={18} className="text-amber-600 shrink-0 mt-0.5" />;
              }

              return (
                <div
                  key={idx}
                  className={`p-3.5 sm:p-4 rounded-lg border flex items-start gap-3 transition-colors ${badgeColor}`}
                >
                  {icon}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm">{alert.title || 'Alert'}</span>
                      <span className="text-[11px] uppercase tracking-wider font-bold px-2 py-0.5 rounded bg-white/60">
                        {alert.severity}
                      </span>
                    </div>
                    <p className="text-xs mt-1 leading-relaxed">{alert.message}</p>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Right-Sizing Suggestions Table */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-slate-800 flex items-center gap-2">
              <Sliders size={18} className="text-blue-600" />
              Venue Right-Sizing Suggestions
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Automated rebalancing recommendations to prevent overpaying for empty capacity
            </p>
          </div>
          {suggestions?.optimization_result_percent > 0 && (
            <span className="text-xs font-semibold px-2.5 py-1 bg-green-100 text-green-800 rounded-full self-start sm:self-auto">
              +{suggestions.optimization_result_percent}% Efficiency Gain
            </span>
          )}
        </div>

        {!suggestions?.suggestions || suggestions.suggestions.length === 0 ? (
          <div className="p-6 text-center text-sm text-slate-500 bg-slate-50 rounded-lg">
            No venue rebalancing needed. Current event assignments match anticipated attendee volumes.
          </div>
        ) : (
          <div className="overflow-x-auto -mx-5 sm:mx-0" tabIndex={0} role="region" aria-label="Right-sizing suggestions table">
            <table className="w-full text-left text-sm border-collapse min-w-[640px]">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 bg-slate-50 text-xs uppercase tracking-wider">
                  <th className="py-3 px-4">Event</th>
                  <th className="py-3 px-4">Attendees</th>
                  <th className="py-3 px-4">Current Venue</th>
                  <th className="py-3 px-4">Suggested Venue</th>
                  <th className="py-3 px-4">Action</th>
                  <th className="py-3 px-4">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {suggestions.suggestions.map((s, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-medium text-slate-900">
                      <div>{s.event_name}</div>
                      <div className="text-xs text-slate-600">{s.date}</div>
                    </td>
                    <td className="py-3 px-4 font-semibold">{s.expected_attendees}</td>
                    <td className="py-3 px-4">
                      <span className="font-medium text-slate-800">{s.current_venue.name}</span>
                      <div className="text-xs text-slate-500">
                        {s.current_venue.fill_percent}% fill ({s.current_venue.capacity} cap)
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="font-medium text-blue-600">{s.suggested_venue.name}</span>
                      <div className="text-xs text-slate-500">
                        {s.suggested_venue.fill_percent}% fill ({s.suggested_venue.capacity} cap)
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <span className={`inline-flex px-2 py-0.5 rounded text-xs font-semibold ${
                        s.action === 'Downsize' ? 'bg-amber-100 text-amber-800' : 'bg-blue-100 text-blue-800'
                      }`}>
                        {s.action}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600 max-w-xs">{s.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* "Find Resources for an Event" Interactive Form & Recommendation */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-6">
        <div>
          <h3 className="text-base font-semibold text-slate-800 flex items-center gap-2">
            <Search size={18} className="text-blue-600" />
            Find Resources for an Event (Recommendation Engine)
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Evaluate optimal venue placement, check resource conflicts, and get scored recommendations
          </p>
        </div>

        <form onSubmit={handleRecommend} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div>
            <label htmlFor="opt-rec-date" className="block text-xs font-medium text-slate-700 mb-1">Date</label>
            <input
              id="opt-rec-date"
              aria-label="Date"
              type="date"
              value={recDate}
              onChange={(e) => setRecDate(e.target.value)}
              className="w-full text-base px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[40px]"
            />
          </div>
          <div>
            <label htmlFor="opt-rec-start" className="block text-xs font-medium text-slate-700 mb-1">Start Time</label>
            <input
              id="opt-rec-start"
              aria-label="Start Time"
              type="time"
              value={recStartTime}
              onChange={(e) => setRecStartTime(e.target.value)}
              className="w-full text-base px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[40px]"
              required
            />
          </div>
          <div>
            <label htmlFor="opt-rec-end" className="block text-xs font-medium text-slate-700 mb-1">End Time</label>
            <input
              id="opt-rec-end"
              aria-label="End Time"
              type="time"
              value={recEndTime}
              onChange={(e) => setRecEndTime(e.target.value)}
              className="w-full text-base px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[40px]"
              required
            />
          </div>
          <div>
            <label htmlFor="opt-rec-attendees" className="block text-xs font-medium text-slate-700 mb-1">Expected Attendees</label>
            <input
              id="opt-rec-attendees"
              aria-label="Expected Attendees"
              type="number"
              min="1"
              value={recAttendees}
              onChange={(e) => setRecAttendees(e.target.value)}
              className="w-full text-base px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[40px]"
              required
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={recLoading}
              className="w-full min-h-[40px] px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg text-sm transition-colors cursor-pointer shadow-sm flex items-center justify-center gap-2"
            >
              {recLoading ? <RefreshCw className="animate-spin" size={16} /> : <Search size={16} />}
              Find Options
            </button>
          </div>
        </form>

        {recError && (
          <div className="p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg text-xs">
            {recError}
          </div>
        )}

        {/* Recommendation Results */}
        {recResult && (
          <div className="mt-6 pt-6 border-t border-slate-200 space-y-6">
            {/* Ranked Venues */}
            <div>
              <h4 className="text-sm font-bold text-slate-800 mb-3 flex items-center gap-2">
                <Building size={16} className="text-blue-600" />
                Ranked Venue Recommendations
              </h4>

              {(recResult.ranked_venues || recResult.venues || []).length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 items-stretch">
                  {(recResult.ranked_venues || recResult.venues || []).map((v, i) => {
                    const venueId = v.venue_id ?? v.id;
                    const isTopChoice = v.is_recommended ?? i === 0;
                    return (
                    <div
                      key={venueId || i}
                      className={`p-4 rounded-xl border transition-all flex flex-col justify-between min-w-0 ${
                        isTopChoice
                          ? 'border-blue-500 bg-blue-50/40 shadow-sm ring-1 ring-blue-500'
                          : 'border-slate-200 bg-white hover:border-slate-300'
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-start justify-between gap-2 mb-2 min-w-0">
                          <span className="font-bold text-slate-900 text-base leading-snug break-words min-w-0">{v.name}</span>
                          {isTopChoice && (
                            <span className="shrink-0 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-blue-600 text-white whitespace-nowrap">
                              Top Choice
                            </span>
                          )}
                        </div>
                        <div className="space-y-1 text-xs text-slate-600 mb-3">
                          <div>Capacity: <span className="font-semibold text-slate-900">{v.capacity}</span> ({v.fill_percent}% fill)</div>
                          <div>Cost: <span className="font-semibold text-slate-900">{formatINR(v.cost_per_day)}/day</span></div>
                          <div>Score: <span className="font-bold text-blue-600">{Math.round(v.score * 100)} / 100</span></div>
                        </div>
                        <p className="text-xs text-slate-500 italic mb-4 leading-relaxed">{v.reason}</p>
                      </div>

                      <div className="pt-3 mt-auto border-t border-slate-100 flex items-center gap-2.5 min-w-0">
                        <select
                          aria-label="Target event for venue assignment"
                          value={assignEventId}
                          onChange={(e) => setAssignEventId(e.target.value)}
                          className="min-w-0 flex-1 w-full text-sm px-2.5 py-2 border border-slate-300 rounded-lg min-h-[40px] bg-white text-slate-700 truncate focus:outline-none focus:ring-2 focus:ring-blue-500"
                        >
                          <option value="">Select event to assign...</option>
                          {eventsList.map((evt) => (
                            <option key={evt.id} value={evt.id}>
                              #{evt.id} {evt.name}
                            </option>
                          ))}
                        </select>
                        <button
                          onClick={() => handleAssignToEvent(venueId)}
                          disabled={assignLoading || !assignEventId}
                          className="shrink-0 whitespace-nowrap px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg text-sm font-medium min-h-[40px] flex items-center justify-center cursor-pointer transition-colors"
                        >
                          Assign
                        </button>
                      </div>
                    </div>
                    );
                  })}
                </div>
              ) : (
                <div className="p-4 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800">
                  <p className="font-semibold mb-1">No venues match the required capacity or time slot without conflict.</p>
                  {recResult.next_available_slots && recResult.next_available_slots.length > 0 && (
                    <div className="mt-2">
                      <p className="font-medium text-amber-900">Next available slots:</p>
                      <ul className="list-disc list-inside mt-1 space-y-0.5">
                        {recResult.next_available_slots.map((slot, sIdx) => (
                          <li key={sIdx}>
                            {slot.venue_name} on {slot.date} ({slot.start_time} - {slot.end_time})
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>

            {assignSuccess && (
              <div className="p-3 bg-green-50 border border-green-200 text-green-800 rounded-lg text-xs flex items-center gap-2">
                <CheckCircle size={16} className="text-emerald-700" />
                {assignSuccess}
              </div>
            )}

            {/* Resource Availability Checks */}
            {(recResult.resource_recommendations || recResult.resources || []).length > 0 && (
              <div>
                <h4 className="text-sm font-bold text-slate-800 mb-3 flex items-center gap-2">
                  <Box size={16} className="text-blue-600" />
                  Resource Availability & Substitutions
                </h4>
                <div className="space-y-2">
                  {(recResult.resource_recommendations || recResult.resources || []).map((res, rIdx) => {
                    const sub = (res.substitutes && res.substitutes[0]) || res.substitute;
                    return (
                    <div
                      key={rIdx}
                      className={`p-3 rounded-lg border flex items-start justify-between gap-4 text-xs ${
                        res.available ? 'bg-green-50/50 border-green-200' : 'bg-amber-50/50 border-amber-200'
                      }`}
                    >
                      <div>
                        <span className="font-bold text-slate-800">
                          {res.name || res.resource?.name || res.requested?.name || 'Resource'}
                        </span>
                        <p className="text-slate-600 mt-0.5">{res.message || res.reason}</p>
                        {sub && (
                          <p className="text-blue-700 font-medium mt-1">
                            Substitute available: {sub.name} ({sub.available_quantity} available)
                          </p>
                        )}
                      </div>
                      <span className={`px-2 py-0.5 rounded font-bold uppercase tracking-wider text-[10px] shrink-0 ${
                        res.available ? 'bg-green-100 text-green-800' : 'bg-amber-100 text-amber-800'
                      }`}>
                        {res.available ? 'Available' : 'Shortage'}
                      </span>
                    </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
