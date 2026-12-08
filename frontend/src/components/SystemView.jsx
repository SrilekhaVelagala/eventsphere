import React, { useState, useEffect } from 'react';
import { API_BASE_URL } from '../config';
import { apiFetch, errText } from '../utils/api';
import {
  Server,
  CheckCircle,
  AlertCircle,
  RefreshCw,
  Database,
  Code,
  ShieldCheck,
  Clock,
  Terminal,
  Activity,
  Check,
  X
} from 'lucide-react';

export default function SystemView({ user }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [health, setHealth] = useState(null);
  const [testResults, setTestResults] = useState(null);
  const [dbCounts, setDbCounts] = useState({
    events: 0,
    venues: 0,
    resources: 0,
    users: 0,
    attendees: 0
  });

  const fetchSystemData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [resHealth, resTests, resEvents, resVenues, resResources, resUsers] = await Promise.all([
        apiFetch(`${API_BASE_URL}/api/health`),
        apiFetch(`${API_BASE_URL}/api/system/test-results`),
        apiFetch(`${API_BASE_URL}/api/events`).catch(() => ({ ok: false })),
        apiFetch(`${API_BASE_URL}/api/venues`).catch(() => ({ ok: false })),
        apiFetch(`${API_BASE_URL}/api/resources`).catch(() => ({ ok: false })),
        apiFetch(`${API_BASE_URL}/api/users`).catch(() => ({ ok: false }))
      ]);

      if (resHealth.ok) {
        setHealth(await resHealth.json());
      } else {
        throw new Error(await errText(resHealth, 'Failed to fetch health status'));
      }

      if (resTests.ok) {
        setTestResults(await resTests.json());
      }

      const counts = { events: 0, venues: 0, resources: 0, users: 0, attendees: 0 };
      if (resEvents.ok) {
        const evts = await resEvents.json();
        counts.events = Array.isArray(evts) ? evts.length : 0;
      }
      if (resVenues.ok) {
        const vens = await resVenues.json();
        counts.venues = Array.isArray(vens) ? vens.length : 0;
      }
      if (resResources.ok) {
        const rsrc = await resResources.json();
        counts.resources = Array.isArray(rsrc) ? rsrc.length : 0;
      }
      if (resUsers.ok) {
        const usrs = await resUsers.json();
        counts.users = Array.isArray(usrs) ? usrs.length : 0;
      }
      setDbCounts(counts);

    } catch (err) {
      console.error(err);
      setError(err.message || 'Error loading system information');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSystemData();
  }, []);

  const formatUptime = (seconds) => {
    if (!seconds && seconds !== 0) return 'N/A';
    const hrs = Math.floor(seconds / 3600);
    const mins = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    if (hrs > 0) return `${hrs}h ${mins}m ${secs}s`;
    if (mins > 0) return `${mins}m ${secs}s`;
    return `${secs}s`;
  };

  if (loading) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 space-y-6">
        <div className="h-8 bg-slate-200 rounded w-64 animate-pulse"></div>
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
            <h3 className="font-semibold text-lg text-red-900">System Information Error</h3>
            <p className="text-sm text-red-700 mt-1">{error}</p>
            <button
              onClick={fetchSystemData}
              className="mt-4 px-4 py-2.5 min-h-[40px] bg-red-600 text-white font-medium rounded-lg text-sm hover:bg-red-700 cursor-pointer transition-colors"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 flex items-center gap-2">
            <Server className="text-blue-600" size={28} />
            System Administration
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Server health telemetry, platform diagnostics, database statistics, and verification audit logs
          </p>
        </div>

        <button
          onClick={fetchSystemData}
          className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[40px] bg-white border border-slate-300 text-slate-700 font-medium rounded-lg text-sm hover:bg-slate-50 cursor-pointer shadow-sm transition-colors self-start sm:self-auto"
        >
          <RefreshCw size={16} />
          Refresh Status
        </button>
      </div>

      {/* Telemetry Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Backend Health */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Backend Health</span>
            <Activity size={18} className="text-emerald-700" />
          </div>
          <div className="flex items-center gap-2">
            <span className={`inline-block w-3 h-3 rounded-full ${
              health?.status === 'healthy' ? 'bg-green-500' : 'bg-red-500'
            }`}></span>
            <span className="text-2xl font-bold text-slate-900 uppercase">
              {health?.status || 'Unknown'}
            </span>
          </div>
          <div className="text-xs text-slate-500">
            Database: <span className="font-medium text-slate-700">{health?.database || 'N/A'}</span>
          </div>
        </div>

        {/* Server Version */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Application Version</span>
            <Code size={18} className="text-blue-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">
            v{health?.version || '2.0.0'}
          </div>
          <div className="text-xs text-slate-500">
            FastAPI • SQLite WAL • React 19
          </div>
        </div>

        {/* Server Uptime */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Uptime</span>
            <Clock size={18} className="text-indigo-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatUptime(health?.uptime_seconds)}
          </div>
          <div className="text-xs text-slate-500">
            {health?.uptime_seconds ? `${health.uptime_seconds} total seconds` : 'Running normally'}
          </div>
        </div>

        {/* Audit Status */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span className="font-semibold text-slate-600">Verification Suites</span>
            <ShieldCheck size={18} className="text-emerald-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {testResults?.total_tests ? `${testResults.total_tests} Tests` : 'No Results'}
          </div>
          <div className="text-xs text-slate-500">
            {testResults?.passed !== undefined
              ? `${testResults.passed} passed (${testResults.total_suites || 0} suites)`
              : 'Audit pending'}
          </div>
        </div>
      </div>

      {/* Database Statistics */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-800 flex items-center gap-2">
          <Database size={18} className="text-blue-600" />
          Database Inventory Counts
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80">
            <span className="text-xs text-slate-500 uppercase font-semibold">Events</span>
            <div className="text-2xl font-bold text-slate-900 mt-1">{dbCounts.events}</div>
          </div>
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80">
            <span className="text-xs text-slate-500 uppercase font-semibold">Venues</span>
            <div className="text-2xl font-bold text-slate-900 mt-1">{dbCounts.venues}</div>
          </div>
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80">
            <span className="text-xs text-slate-500 uppercase font-semibold">Resources</span>
            <div className="text-2xl font-bold text-slate-900 mt-1">{dbCounts.resources}</div>
          </div>
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-200/80">
            <span className="text-xs text-slate-500 uppercase font-semibold">Users</span>
            <div className="text-2xl font-bold text-slate-900 mt-1">{dbCounts.users}</div>
          </div>
        </div>
      </div>

      {/* Latest Test Results */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-800 flex items-center gap-2">
              <Terminal size={18} className="text-blue-600" />
              Automated Test Results & Verification Record
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Live audit record loaded from system test-results endpoint
            </p>
          </div>
          {testResults?.status && (
            <span className={`text-xs px-2.5 py-1 rounded-full font-bold self-start sm:self-auto ${
              testResults.status === 'All tests passed'
                ? 'bg-green-100 text-green-800'
                : 'bg-slate-100 text-slate-700'
            }`}>
              {testResults.status}
            </span>
          )}
        </div>

        {!testResults || (!testResults.results && !testResults.suites) || (testResults.total_tests === 0) ? (
          <div className="p-8 text-center text-sm text-slate-500 bg-slate-50 rounded-xl border border-dashed border-slate-200">
            No test results recorded yet. Run `python backend/run_all_tests.py` to record live test results.
          </div>
        ) : (
          <div className="overflow-x-auto -mx-5 sm:mx-0" tabIndex={0} role="region" aria-label="Backend test suites results table">
            <table className="w-full text-left text-sm border-collapse min-w-[640px]">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 bg-slate-50 text-xs uppercase tracking-wider">
                  <th className="py-3 px-4">Test Suite</th>
                  <th className="py-3 px-4">Tests</th>
                  <th className="py-3 px-4">Passed</th>
                  <th className="py-3 px-4">Failed</th>
                  <th className="py-3 px-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {(testResults.results || testResults.suites || []).map((suite, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-mono text-xs font-semibold text-slate-900">
                      {suite.suite || suite.name || `Suite #${idx + 1}`}
                    </td>
                    <td className="py-3 px-4">{suite.tests || suite.count || 0}</td>
                    <td className="py-3 px-4 text-emerald-700 font-medium">{suite.passed || 0}</td>
                    <td className="py-3 px-4 text-red-600 font-medium">{suite.failed || 0}</td>
                    <td className="py-3 px-4">
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                        (suite.failed || 0) === 0 ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                      }`}>
                        {(suite.failed || 0) === 0 ? <Check size={12} /> : <X size={12} />}
                        {(suite.failed || 0) === 0 ? 'PASS' : 'FAIL'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Build and Environment Info */}
      <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-800">Build & Platform Details</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/60">
            <div className="text-slate-400 font-medium">Frontend Stack</div>
            <div className="font-semibold text-slate-800 mt-1">React 19 + Vite 8 + Tailwind CSS</div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/60">
            <div className="text-slate-400 font-medium">Visualization</div>
            <div className="font-semibold text-slate-800 mt-1">Recharts (Code-split dynamic chunk)</div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200/60">
            <div className="text-slate-400 font-medium">Backend Stack</div>
            <div className="font-semibold text-slate-800 mt-1">FastAPI + SQLAlchemy + SQLite</div>
          </div>
        </div>
      </div>
    </div>
  );
}
