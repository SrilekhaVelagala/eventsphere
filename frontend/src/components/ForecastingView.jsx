import React, { useState, useEffect } from 'react';
import { API_BASE_URL } from '../config';
import { apiFetch, errText, formatINR } from '../utils/api';
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from 'recharts';
import {
  TrendingDown,
  TrendingUp,
  LineChart,
  Users,
  Building,
  Box,
  Wallet,
  Play,
  RefreshCw,
  AlertTriangle,
  AlertCircle,
  CheckCircle,
  HelpCircle,
  Activity,
  Layers,
  Calendar,
  Check
} from 'lucide-react';

export default function ForecastingView({ user }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [horizonMonths, setHorizonMonths] = useState(6);

  const [summary, setSummary] = useState(null);
  const [attendanceData, setAttendanceData] = useState(null);
  const [resourceDemands, setResourceDemands] = useState([]);
  const [forecastEvents, setForecastEvents] = useState([]);
  const [integrations, setIntegrations] = useState([]);

  const [runLoading, setRunLoading] = useState(false);
  const [runMessage, setRunMessage] = useState('');

  const fetchForecastData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [resSummary, resAttendance, resResources, resEvents, resIntegrations] = await Promise.all([
        apiFetch(`${API_BASE_URL}/api/forecast/summary?months=${horizonMonths}`),
        apiFetch(`${API_BASE_URL}/api/forecast/attendance?months=${horizonMonths}`),
        apiFetch(`${API_BASE_URL}/api/forecast/resources?months=${horizonMonths}`),
        apiFetch(`${API_BASE_URL}/api/forecast/events`),
        apiFetch(`${API_BASE_URL}/api/forecast/integrations`)
      ]);

      if (!resSummary.ok) throw new Error(await errText(resSummary, 'Failed to load forecast summary'));
      if (!resAttendance.ok) throw new Error(await errText(resAttendance, 'Failed to load attendance forecast'));
      if (!resResources.ok) throw new Error(await errText(resResources, 'Failed to load resource forecast'));
      if (!resEvents.ok) throw new Error(await errText(resEvents, 'Failed to load forecasted events'));
      if (!resIntegrations.ok) throw new Error(await errText(resIntegrations, 'Failed to load integrations status'));

      const dataSummary = await resSummary.json();
      const dataAttendance = await resAttendance.json();
      const dataResources = await resResources.json();
      const dataEvents = await resEvents.json();
      const dataIntegrations = await resIntegrations.json();

      setSummary(dataSummary);
      setAttendanceData(dataAttendance);
      setResourceDemands(Array.isArray(dataResources) ? dataResources : []);
      setForecastEvents(Array.isArray(dataEvents) ? dataEvents : []);
      setIntegrations(
        Array.isArray(dataIntegrations)
          ? dataIntegrations
          : (Array.isArray(dataIntegrations?.integrations) ? dataIntegrations.integrations : [])
      );
    } catch (err) {
      console.error(err);
      setError(err.message || 'Error loading forecast data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchForecastData();
  }, [horizonMonths]);

  const handleRunAnalysis = async () => {
    setRunLoading(true);
    setRunMessage('');
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/forecast/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ months: horizonMonths })
      });
      if (!res.ok) throw new Error(await errText(res, 'Failed to run forecast'));
      const data = await res.json();
      setRunMessage(`Forecast analysis completed successfully (Run #${data.run_id})`);
      fetchForecastData();
    } catch (err) {
      alert(err.message || 'Error running forecast analysis');
    } finally {
      setRunLoading(false);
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
            <h3 className="font-semibold text-lg text-red-900">Forecasting Error</h3>
            <p className="text-sm text-red-700 mt-1">{error}</p>
            <button
              onClick={fetchForecastData}
              className="mt-4 px-4 py-2.5 min-h-[40px] bg-red-600 text-white font-medium rounded-lg text-sm hover:bg-red-700 cursor-pointer transition-colors"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Prepare combined timeline data for Attendance Forecast Chart
  // historical points: { month, actual: attendees }
  // forecast points: { month, forecast: attendees, lower_bound, upper_bound }
  const combinedChartData = [];
  const hist = attendanceData?.historical_series || [];
  const fcast = attendanceData?.forecast_series || [];

  hist.forEach((h) => {
    combinedChartData.push({
      month: h.month,
      actual: h.attendees,
      forecast: null,
      range: null
    });
  });

  // Connect last historical point to first forecast point for visual continuity
  if (hist.length > 0 && fcast.length > 0) {
    const lastHist = hist[hist.length - 1];
    const matchIdx = combinedChartData.findIndex((c) => c.month === lastHist.month);
    if (matchIdx !== -1) {
      combinedChartData[matchIdx].forecast = lastHist.attendees;
    }
  }

  fcast.forEach((f) => {
    combinedChartData.push({
      month: f.month,
      actual: null,
      forecast: f.attendees,
      lower_bound: f.lower_bound,
      upper_bound: f.upper_bound,
      range: [f.lower_bound, f.upper_bound]
    });
  });

  const cards = summary?.cards || {};
  const insights = summary?.insights || {};

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 flex items-center gap-2">
            <LineChart className="text-blue-600" size={28} />
            Operational Forecasting
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Predictive attendance trends, resource shortfall warnings, and event planning projections
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Horizon Selector */}
          <div className="flex items-center gap-2 bg-white border border-slate-300 rounded-lg px-3 py-1.5 shadow-sm">
            <span className="text-xs text-slate-500 font-medium">Horizon:</span>
            <select
              aria-label="Forecast horizon months"
              value={horizonMonths}
              onChange={(e) => setHorizonMonths(parseInt(e.target.value, 10))}
              className="text-sm font-semibold text-slate-800 bg-transparent focus:outline-none cursor-pointer"
            >
              <option value={3}>3 Months</option>
              <option value={6}>6 Months</option>
              <option value={9}>9 Months</option>
              <option value={12}>12 Months</option>
            </select>
          </div>

          {/* Run Analysis Button */}
          <button
            onClick={handleRunAnalysis}
            disabled={runLoading}
            className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[40px] bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg text-sm shadow-sm transition-colors cursor-pointer disabled:opacity-50"
          >
            {runLoading ? <RefreshCw className="animate-spin" size={16} /> : <Play size={16} />}
            Run Forecast Analysis
          </button>
        </div>
      </div>

      {runMessage && (
        <div className="p-4 bg-green-50 border border-green-200 text-green-800 rounded-xl text-sm flex items-center gap-2">
          <CheckCircle size={18} className="text-emerald-700 shrink-0" />
          <span>{runMessage}</span>
        </div>
      )}

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Forecasted Attendees */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Forecasted Attendees</span>
            <Users size={18} className="text-blue-600" />
          </div>
          <div className="text-3xl font-extrabold text-slate-900">
            {cards.forecasted_attendees?.value?.toLocaleString() || '0'}
          </div>
          <div className="flex items-center gap-1.5 text-xs">
            {cards.forecasted_attendees?.change_percent >= 0 ? (
              <span className="text-emerald-700 font-semibold flex items-center">
                <TrendingUp size={14} className="mr-0.5" />
                +{cards.forecasted_attendees?.change_percent}%
              </span>
            ) : (
              <span className="text-amber-600 font-semibold flex items-center">
                <TrendingDown size={14} className="mr-0.5" />
                {cards.forecasted_attendees?.change_percent}%
              </span>
            )}
            <span className="text-slate-600 font-medium">vs historical {horizonMonths}M</span>
          </div>
        </div>

        {/* Required Venues */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Required Venues</span>
            <Building size={18} className="text-indigo-600" />
          </div>
          <div className="text-3xl font-extrabold text-slate-900">
            {cards.required_venues?.value || '1'}
          </div>
          <div className="text-xs text-slate-500">
            Peak concurrency needed: {cards.required_venues?.value || 1} {cards.required_venues?.unit || 'venues/day'}
          </div>
        </div>

        {/* Required Equipment */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Required Equipment</span>
            <Box size={18} className="text-amber-600" />
          </div>
          <div className="text-3xl font-extrabold text-slate-900">
            {cards.required_equipment?.value || '0'}
          </div>
          <div className="text-xs text-slate-500">
            Projected demand: {cards.required_equipment?.value} {cards.required_equipment?.unit || 'units/month'}
          </div>
        </div>

        {/* Estimated Budget */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Estimated Budget</span>
            <Wallet size={18} className="text-emerald-600" />
          </div>
          <div className="text-3xl font-extrabold text-slate-900">
            {cards.estimated_budget?.value_rupees ? formatINR(cards.estimated_budget.value_rupees) : '₹0'}
          </div>
          <div className="text-xs text-slate-500">
            ~₹{cards.estimated_budget?.spend_per_attendee_rupees || 500} / attendee spend
          </div>
        </div>
      </div>

      {/* Attendance Forecast Chart */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-800 flex items-center gap-2">
              <TrendingUp size={18} className="text-blue-600" />
              Monthly Attendance Forecast Series
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Historical check-in attendance trend alongside OLS predictive horizon and confidence bounds
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-blue-50 text-blue-700 font-medium">
              Model: {summary?.method || 'OLS Linear Regression'}
            </span>
            <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded font-medium ${
              summary?.confidence === 'High'
                ? 'bg-green-50 text-green-700'
                : summary?.confidence === 'Medium'
                ? 'bg-amber-50 text-amber-700'
                : 'bg-slate-100 text-slate-700'
            }`}>
              Confidence: {summary?.confidence || 'High'}
            </span>
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={combinedChartData} margin={{ top: 15, right: 15, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748b' }} />
              <YAxis tick={{ fontSize: 12, fill: '#64748b' }} />
              <Tooltip
                contentStyle={{ backgroundColor: '#ffffff', borderColor: '#e2e8f0', borderRadius: '8px', fontSize: '12px' }}
                formatter={(val, name) => [val ? `${val} attendees` : 'N/A', name]}
              />
              <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
              <Area
                type="monotone"
                dataKey="upper_bound"
                name="Confidence Upper Bound"
                stroke="none"
                fill="#bfdbfe"
                fillOpacity={0.4}
              />
              <Area
                type="monotone"
                dataKey="lower_bound"
                name="Confidence Lower Bound"
                stroke="none"
                fill="#ffffff"
                fillOpacity={0.8}
              />
              <Line
                type="monotone"
                dataKey="actual"
                name="Historical Attendees"
                stroke="#2563eb"
                strokeWidth={2.5}
                dot={{ r: 3 }}
              />
              <Line
                type="monotone"
                dataKey="forecast"
                name="Projected Forecast"
                stroke="#8b5cf6"
                strokeWidth={2.5}
                strokeDasharray="5 5"
                dot={{ r: 4 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Forecast Insights & Accuracy Row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <h4 className="text-xs font-bold text-slate-600 uppercase tracking-wider">Model Accuracy</h4>
          <div className="text-2xl font-bold text-slate-800">
            {summary?.backtest_mape !== null && summary?.backtest_mape !== undefined
              ? `${summary.backtest_mape}% MAPE`
              : 'N/A'}
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            Backtest Mean Absolute Percentage Error calculated by holding out the last 3 historical months.
          </p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <h4 className="text-xs font-bold text-slate-600 uppercase tracking-wider">Peak Attendance Season</h4>
          <div className="text-2xl font-bold text-slate-800">
            {insights.peak_season?.month || 'N/A'}
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            Projected peak with ~{insights.peak_season?.expected_attendees || 0} attendees expected.
          </p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <h4 className="text-xs font-bold text-slate-600 uppercase tracking-wider">Resource Readiness</h4>
          <div className="flex items-center gap-2">
            <span className={`text-xl font-bold ${
              insights.resource_readiness?.status === 'Ready' ? 'text-emerald-700' : 'text-amber-600'
            }`}>
              {insights.resource_readiness?.status || 'Ready'}
            </span>
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            {insights.resource_readiness?.note || 'All resources sufficient for projected demand'}
          </p>
        </div>
      </div>

      {/* Resource Demand Forecast Table */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-800 flex items-center gap-2">
              <Box size={18} className="text-blue-600" />
              Resource Demand & Shortfall Projections
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Comparison of current total stock with projected monthly demand
            </p>
          </div>
        </div>

        {resourceDemands.length === 0 ? (
          <div className="p-6 text-center text-sm text-slate-500 bg-slate-50 rounded-lg">
            No resource demand data available.
          </div>
        ) : (
          <div className="overflow-x-auto -mx-5 sm:mx-0" tabIndex={0} role="region" aria-label="Resource demand table">
            <table className="w-full text-left text-sm border-collapse min-w-[640px]">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 bg-slate-50 text-xs uppercase tracking-wider">
                  <th className="py-3 px-4">Resource</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4">Total Stock</th>
                  <th className="py-3 px-4">Monthly Demand</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Shortfall</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {resourceDemands.map((r, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-semibold text-slate-900">{r.name}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">{r.type}</td>
                    <td className="py-3 px-4 font-medium">{r.total_quantity} units</td>
                    <td className="py-3 px-4 font-medium text-blue-600">{r.monthly_forecast_demand} units/mo</td>
                    <td className="py-3 px-4">
                      <span className={`inline-flex px-2 py-0.5 rounded text-xs font-bold uppercase tracking-wider ${
                        r.status === 'shortfall' ? 'bg-red-100 text-red-800' : 'bg-green-100 text-green-800'
                      }`}>
                        {r.status === 'shortfall' ? 'Shortfall' : 'Sufficient'}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-bold text-xs">
                      {r.shortfall_units > 0 ? (
                        <span className="text-red-600">-{r.shortfall_units} units</span>
                      ) : (
                        <span className="text-slate-400">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Forecasted Upcoming Events List */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div>
          <h2 className="text-base font-semibold text-slate-800 flex items-center gap-2">
            <Calendar size={18} className="text-blue-600" />
            Upcoming Events Expected Attendance
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Adjusted expectations using historical category turnout ratios and venue capacity caps
          </p>
        </div>

        {forecastEvents.length === 0 ? (
          <div className="p-6 text-center text-sm text-slate-500 bg-slate-50 rounded-lg">
            No upcoming events scheduled.
          </div>
        ) : (
          <div className="overflow-x-auto -mx-5 sm:mx-0" tabIndex={0} role="region" aria-label="Upcoming events attendance forecast table">
            <table className="w-full text-left text-sm border-collapse min-w-[640px]">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 bg-slate-50 text-xs uppercase tracking-wider">
                  <th className="py-3 px-4">Event</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Venue & Capacity</th>
                  <th className="py-3 px-4">Initial Expected</th>
                  <th className="py-3 px-4">Confirmed</th>
                  <th className="py-3 px-4">Forecast Expected</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {forecastEvents.map((evt, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-semibold text-slate-900">{evt.name}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">{evt.date}</td>
                    <td className="py-3 px-4 text-xs font-medium text-slate-600">{evt.category}</td>
                    <td className="py-3 px-4 text-xs">
                      <div>{evt.venue_name}</div>
                      <div className="text-slate-400">Cap: {evt.venue_capacity}</div>
                    </td>
                    <td className="py-3 px-4 text-slate-600">{evt.initial_expected}</td>
                    <td className="py-3 px-4 text-slate-600">{evt.confirmed_registrations}</td>
                    <td className="py-3 px-4 font-bold text-blue-600">
                      {evt.forecast_expected_attendees}
                      <span className="text-[10px] text-slate-400 font-normal ml-1">
                        ({evt.ratio_type} {evt.ratio_used}x)
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Operational Integrations Status */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div>
          <h2 className="text-base font-semibold text-slate-800 flex items-center gap-2">
            <Activity size={18} className="text-blue-600" />
            Integrations & Subsystems Connectivity
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time latency and status of internal services supporting operational forecasting
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {integrations.map((item, idx) => (
            <div key={idx} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm text-slate-800">{item.service}</span>
                <span className={`inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded ${
                  item.status === 'Connected' ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                }`}>
                  {item.status === 'Connected' ? <Check size={12} /> : <AlertCircle size={12} />}
                  {item.status}
                </span>
              </div>
              <div className="text-xs text-slate-500 font-mono">{item.endpoint}</div>
              <div className="flex items-center justify-between text-xs pt-2 border-t border-slate-200/60">
                <span className="text-slate-400">Latency:</span>
                <span className="font-medium text-slate-700">{item.latency_ms} ms</span>
              </div>
              <p className="text-[11px] text-slate-500 italic truncate">{item.details}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
