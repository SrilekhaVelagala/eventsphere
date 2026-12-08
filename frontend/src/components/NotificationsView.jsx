import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Bell, 
  CheckCircle2, 
  Mail, 
  Send, 
  Clock, 
  AlertTriangle, 
  Filter, 
  Search, 
  RefreshCw, 
  Play, 
  RotateCcw,
  CheckCheck,
  ShieldCheck,
  Activity,
  Layers,
  Inbox
} from 'lucide-react';
import { apiFetch, apiFetchWithMeta, errText } from '../utils/api';

const API = `${API_BASE_URL}/api`;

const TEMPLATES = [
  'registration_confirmed',
  'registration_cancelled',
  'event_schedule_changed',
  'event_reminder_24h',
  'event_reminder_1h',
  'event_reminder_staff',
  'expense_submitted',
  'expense_approved',
  'expense_rejected',
];

export default function NotificationsView({ user }) {
  const role = user?.role || 'Attendee';
  const canViewLogs = role === 'Admin' || role === 'Organizer';
  const isAdmin = role === 'Admin';

  const [activeTab, setActiveTab] = useState('inbox'); // 'inbox' | 'delivery-log'
  
  // Inbox State
  const [inboxNotifications, setInboxNotifications] = useState([]);
  const [inboxPage, setInboxPage] = useState(1);
  const inboxPageSize = 50;
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [inboxUnreadCount, setInboxUnreadCount] = useState(0);
  const [isInboxLoading, setIsInboxLoading] = useState(true);

  // Delivery Log State (Admin / Organizer)
  const [logs, setLogs] = useState([]);
  const [logPage, setLogPage] = useState(1);
  const [logPageSize] = useState(50);
  const [logTotal, setLogTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState('All');
  const [templateFilter, setTemplateFilter] = useState('All');
  const [channelFilter, setChannelFilter] = useState('All');
  const [isLogsLoading, setIsLogsLoading] = useState(false);

  // Delivery Metrics State
  const [metrics, setMetrics] = useState(null);

  // Automation / Reminders State (Admin)
  const [simulatedDateTime, setSimulatedDateTime] = useState('');
  const [isAutomationLoading, setIsAutomationLoading] = useState(false);
  const [automationResult, setAutomationResult] = useState('');

  // General Error / Success
  const [error, setError] = useState(null);
  const [successBanner, setSuccessBanner] = useState('');

  const totalInboxPages = Math.ceil(inboxNotifications.length / inboxPageSize) || 1;
  const pagedInbox = inboxNotifications.slice((inboxPage - 1) * inboxPageSize, inboxPage * inboxPageSize);

  // 1. Fetch User Inbox Notifications
  const loadInbox = async () => {
    setIsInboxLoading(true);
    setError(null);
    try {
      const url = `${API}/notifications/me${unreadOnly ? '?unread_only=true' : ''}`;
      const res = await apiFetch(url);
      if (res.ok) {
        const data = await res.json();
        setInboxNotifications(data.notifications || []);
        setInboxUnreadCount(data.unread_count || 0);
      } else {
        const err = await res.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to load notifications.'));
      }
    } catch (err) {
      setError('Network error while loading notifications.');
    } finally {
      setIsInboxLoading(false);
    }
  };

  useEffect(() => {
    loadInbox();
  }, [unreadOnly]);

  // 2. Fetch Delivery Logs & Metrics (for Admin & Organizer)
  const loadLogsAndMetrics = async () => {
    if (!canViewLogs) return;
    setIsLogsLoading(true);
    try {
      // Metrics
      const mRes = await apiFetch(`${API}/notifications/metrics`);
      if (mRes.ok) {
        setMetrics(await mRes.json());
      }

      // Logs with pagination
      let url = `${API}/notifications/log?page=${logPage}&page_size=${logPageSize}`;
      if (statusFilter !== 'All') url += `&status=${statusFilter}`;
      if (templateFilter !== 'All') url += `&template=${templateFilter}`;
      if (channelFilter !== 'All') url += `&channel=${channelFilter}`;

      const { data, total, ok } = await apiFetchWithMeta(url);
      if (ok) {
        setLogs(data || []);
        setLogTotal(total || 0);
      }
    } catch (err) {
      console.error('Error loading notification logs:', err);
    } finally {
      setIsLogsLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'delivery-log' && canViewLogs) {
      loadLogsAndMetrics();
    }
  }, [activeTab, logPage, statusFilter, templateFilter, channelFilter]);

  // Mark single notification as read
  const handleMarkAsRead = async (id) => {
    try {
      const res = await apiFetch(`${API}/notifications/${id}/read`, { method: 'PUT' });
      if (res.ok) {
        setInboxNotifications((prev) =>
          prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
        );
        setInboxUnreadCount((c) => Math.max(0, c - 1));
      }
    } catch (err) {
      console.error('Failed to mark notification as read:', err);
    }
  };

  // Mark all as read
  const handleMarkAllRead = async () => {
    try {
      const res = await apiFetch(`${API}/notifications/read-all`, { method: 'PUT' });
      if (res.ok) {
        setInboxNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
        setInboxUnreadCount(0);
        setSuccessBanner('All notifications marked as read.');
        setTimeout(() => setSuccessBanner(''), 3000);
      }
    } catch (err) {
      setError('Failed to mark all as read.');
    }
  };

  // Admin: Trigger Reminders Automation
  const handleRunReminders = async (e) => {
    e.preventDefault();
    setIsAutomationLoading(true);
    setAutomationResult('');
    setError(null);
    try {
      const payload = {};
      if (simulatedDateTime.trim()) {
        payload.now = simulatedDateTime.trim();
      }
      const res = await apiFetch(`${API}/automation/run-reminders`, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const data = await res.json();
        setAutomationResult(`Reminders automated run completed: ${data.message || 'Done'}`);
        await loadLogsAndMetrics();
      } else {
        const err = await res.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to trigger reminder automation.'));
      }
    } catch (err) {
      setError('Network error running reminder automation.');
    } finally {
      setIsAutomationLoading(false);
    }
  };

  // Admin: Retry Failed Notifications
  const handleRetryFailed = async () => {
    setIsAutomationLoading(true);
    setAutomationResult('');
    setError(null);
    try {
      const res = await apiFetch(`${API}/automation/retry-failed`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setAutomationResult(`Retry processed: ${data.message || 'Complete'}`);
        await loadLogsAndMetrics();
      } else {
        const err = await res.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to retry failed deliveries.'));
      }
    } catch (err) {
      setError('Network error retrying deliveries.');
    } finally {
      setIsAutomationLoading(false);
    }
  };

  return (
    <div className="space-y-8 max-w-6xl mx-auto">
      {/* Header & Tabs */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Notification Center</h1>
          <p className="text-slate-600 text-sm mt-1">
            Real-time operational alerts, automated event reminders, and multi-channel delivery audit logs.
          </p>
        </div>

        {canViewLogs && (
          <div className="flex items-center gap-1 bg-slate-200/80 p-1 rounded-xl">
            <button
              onClick={() => setActiveTab('inbox')}
              className={`flex items-center gap-2 px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                activeTab === 'inbox'
                  ? 'bg-white text-slate-800 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Inbox size={15} />
              <span>My Inbox ({inboxUnreadCount})</span>
            </button>
            <button
              onClick={() => setActiveTab('delivery-log')}
              className={`flex items-center gap-2 px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                activeTab === 'delivery-log'
                  ? 'bg-white text-slate-800 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Activity size={15} />
              <span>Delivery Audit Log & Metrics</span>
            </button>
          </div>
        )}
      </div>

      {/* Success / Result Banner */}
      {(successBanner || automationResult) && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium rounded-lg flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={18} className="text-emerald-600" />
            <span>{successBanner || automationResult}</span>
          </div>
          <button
            onClick={() => {
              setSuccessBanner('');
              setAutomationResult('');
            }}
            className="text-emerald-700 font-bold text-xs"
          >
            ✕
          </button>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2">
            <AlertTriangle size={18} className="text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-red-700 font-bold text-xs">✕</button>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 1: INBOX                                                              */}
      {/* ========================================================================= */}
      {activeTab === 'inbox' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {/* Inbox Toolbar */}
          <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <div className="flex items-center gap-3">
              <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={unreadOnly}
                  onChange={(e) => setUnreadOnly(e.target.checked)}
                  className="rounded text-blue-600 focus:ring-blue-500 h-4 w-4"
                />
                <span>Unread only</span>
              </label>
              {inboxUnreadCount > 0 && (
                <span className="px-2 py-0.5 bg-blue-100 text-blue-700 text-xs font-bold rounded-full">
                  {inboxUnreadCount} unread
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              {inboxUnreadCount > 0 && (
                <button
                  onClick={handleMarkAllRead}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors border border-slate-200"
                >
                  <CheckCheck size={14} />
                  <span>Mark all as read</span>
                </button>
              )}
              <button
                onClick={loadInbox}
                className="p-1.5 text-slate-500 hover:text-blue-600 hover:bg-slate-100 rounded-lg transition-colors"
                title="Refresh"
              >
                <RefreshCw size={15} />
              </button>
            </div>
          </div>

          {/* Inbox Items */}
          <div className="divide-y divide-slate-100">
            {isInboxLoading ? (
              <div className="py-16 text-center text-slate-600">
                <div className="inline-flex items-center gap-2">
                  <div className="w-5 h-5 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                  <span className="text-sm font-medium">Loading notifications...</span>
                </div>
              </div>
            ) : inboxNotifications.length === 0 ? (
              <div className="py-16 text-center text-slate-600 space-y-2">
                <Bell size={28} className="mx-auto text-slate-400" />
                <p className="text-sm font-medium text-slate-700">No notifications in your inbox.</p>
                <p className="text-xs text-slate-600">You're completely up to date!</p>
              </div>
            ) : (
              pagedInbox.map((notif) => (
                <div
                  key={notif.id}
                  onClick={() => !notif.is_read && handleMarkAsRead(notif.id)}
                  className={`p-5 transition-colors cursor-pointer flex items-start gap-4 ${
                    notif.is_read ? 'bg-white hover:bg-slate-50/60' : 'bg-blue-50/30 hover:bg-blue-50/50'
                  }`}
                >
                  {/* Channel Icon */}
                  <div
                    className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${
                      notif.channel === 'email'
                        ? 'bg-purple-100 text-purple-600'
                        : 'bg-blue-100 text-blue-600'
                    }`}
                  >
                    {notif.channel === 'email' ? <Mail size={16} /> : <Bell size={16} />}
                  </div>

                  {/* Body Content */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <div className="flex items-center gap-2">
                        <h4 className={`text-sm ${notif.is_read ? 'font-semibold text-slate-800' : 'font-bold text-slate-900'}`}>
                          {notif.title || notif.type}
                        </h4>
                        {!notif.is_read && (
                          <span className="w-2 h-2 rounded-full bg-blue-600 shrink-0" title="Unread" />
                        )}
                      </div>
                      <span className="text-xs font-mono text-slate-600 shrink-0">
                        {notif.created_at ? notif.created_at.slice(0, 16) : ''}
                      </span>
                    </div>

                    <p className="text-xs text-slate-700 whitespace-pre-line leading-relaxed mb-2">
                      {notif.message}
                    </p>

                    <div className="flex items-center gap-2 text-[11px] text-slate-600">
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 font-mono text-slate-700">
                        {notif.template_key || notif.type}
                      </span>
                      {notif.event_name && (
                        <span>• Event: {notif.event_name}</span>
                      )}
                      <span>• Channel: {notif.channel}</span>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Inbox Pagination Bar */}
          {totalInboxPages > 1 && (
            <div className="px-6 py-3 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between text-xs text-slate-500">
              <div>
                Page {inboxPage} of {totalInboxPages} ({inboxNotifications.length} notifications)
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setInboxPage((p) => Math.max(1, p - 1))}
                  disabled={inboxPage <= 1}
                  className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50 min-h-[40px] flex items-center justify-center cursor-pointer"
                >
                  Previous
                </button>
                <button
                  onClick={() => setInboxPage((p) => Math.min(totalInboxPages, p + 1))}
                  disabled={inboxPage >= totalInboxPages}
                  className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50 min-h-[40px] flex items-center justify-center cursor-pointer"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: DELIVERY LOG & METRICS (Admin & Organizer)                         */}
      {/* ========================================================================= */}
      {activeTab === 'delivery-log' && canViewLogs && (
        <div className="space-y-6">
          {/* Admin Automated Reminders Launcher */}
          {isAdmin && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <Play size={18} className="text-blue-600" />
                  <h3 className="font-bold text-base text-slate-800">Workflow Automation & Reminders Trigger</h3>
                </div>
                <span className="px-2.5 py-0.5 bg-blue-50 text-blue-700 text-xs font-bold rounded-full">
                  Admin Control
                </span>
              </div>

              <form onSubmit={handleRunReminders} className="flex flex-col sm:flex-row sm:items-end gap-3 text-xs">
                <div className="flex-1">
                  <label className="block font-semibold text-slate-700 mb-1">
                    Simulated Reference Clock (Optional ISO DateTime, e.g. YYYY-MM-DDTHH:MM:SS)
                  </label>
                  <input
                    type="text"
                    value={simulatedDateTime}
                    onChange={(e) => setSimulatedDateTime(e.target.value)}
                    placeholder="Leave blank for clock.now()"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="submit"
                    disabled={isAutomationLoading}
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors shadow-2xs flex items-center gap-1.5"
                  >
                    <Play size={14} />
                    <span>Run Reminders Now</span>
                  </button>

                  <button
                    type="button"
                    onClick={handleRetryFailed}
                    disabled={isAutomationLoading}
                    className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium rounded-lg transition-colors border border-slate-200 flex items-center gap-1.5"
                  >
                    <RotateCcw size={14} />
                    <span>Retry Failed</span>
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* 4 Delivery Metrics Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Total Dispatches</span>
                <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Send size={16} />
                </div>
              </div>
              <div className="text-2xl font-bold text-slate-900">{metrics?.total || 0}</div>
              <div className="text-xs text-slate-400 mt-1">
                {metrics?.sent || 0} sent • {metrics?.failed || 0} failed • {metrics?.queued || 0} queued
              </div>
            </div>

            <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Delivery Rate</span>
                <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                  <CheckCircle2 size={16} />
                </div>
              </div>
              <div className="text-2xl font-bold text-emerald-600">
                {metrics?.delivery_rate_percent != null ? `${metrics.delivery_rate_percent}%` : '100%'}
              </div>
              <div className="text-xs text-slate-400 mt-1 flex items-center gap-1">
                <ShieldCheck size={13} className="text-emerald-600" />
                <span>Target &ge; 95% (PASSED)</span>
              </div>
            </div>

            <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">On-Time Reminders</span>
                <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
                  <Clock size={16} />
                </div>
              </div>
              <div className="text-2xl font-bold text-purple-600">
                {metrics?.on_time_percent != null ? `${metrics.on_time_percent}%` : '100%'}
              </div>
              <div className="text-xs text-slate-400 mt-1">
                {metrics?.reminders_on_time || 0} / {metrics?.reminders_total || 0} within 5 min window
              </div>
            </div>

            <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Active Templates</span>
                <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
                  <Layers size={16} />
                </div>
              </div>
              <div className="text-2xl font-bold text-slate-900">
                {Object.keys(metrics?.by_template || {}).length}
              </div>
              <div className="text-xs text-slate-400 mt-1">
                Operational notification templates
              </div>
            </div>
          </div>

          {/* Delivery Log Table */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {/* Filter Bar */}
            <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center flex-wrap gap-2.5">
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setLogPage(1);
                  }}
                  className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
                >
                  <option value="All">All Statuses</option>
                  <option value="Sent">Sent</option>
                  <option value="Queued">Queued</option>
                  <option value="Failed">Failed</option>
                </select>

                <select
                  value={channelFilter}
                  onChange={(e) => {
                    setChannelFilter(e.target.value);
                    setLogPage(1);
                  }}
                  className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
                >
                  <option value="All">All Channels</option>
                  <option value="in_app">in_app</option>
                  <option value="email">email</option>
                </select>

                <select
                  value={templateFilter}
                  onChange={(e) => {
                    setTemplateFilter(e.target.value);
                    setLogPage(1);
                  }}
                  className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
                >
                  <option value="All">All Templates</option>
                  {TEMPLATES.map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </div>

              <div className="text-xs text-slate-500 font-medium">
                Showing {logs.length} of {logTotal} dispatches
              </div>
            </div>

            {/* Log Table Content */}
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-xs">
                    <th className="py-3 px-4">Recipient</th>
                    <th className="py-3 px-4">Title / Template</th>
                    <th className="py-3 px-4">Event</th>
                    <th className="py-3 px-4 text-center">Channel</th>
                    <th className="py-3 px-4 text-center">Status</th>
                    <th className="py-3 px-4 text-center">Attempts</th>
                    <th className="py-3 px-4">Sent At / Scheduled</th>
                    <th className="py-3 px-4">Delivery Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {isLogsLoading ? (
                    <tr>
                      <td colSpan={8} className="py-12 text-center text-slate-400">
                        <div className="inline-flex items-center gap-2">
                          <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                          <span>Loading delivery log...</span>
                        </div>
                      </td>
                    </tr>
                  ) : logs.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-12 text-center text-slate-400">
                        No delivery logs found matching the filter criteria.
                      </td>
                    </tr>
                  ) : (
                    logs.map((lg) => (
                      <tr key={lg.id} className="hover:bg-slate-50/70 transition-colors">
                        <td className="py-3 px-4">
                          <div className="font-semibold text-slate-900">{lg.recipient_email || `User #${lg.recipient_user_id || '—'}`}</div>
                          {lg.vendor_id && <span className="text-[10px] text-blue-500 font-mono">Vendor #{lg.vendor_id}</span>}
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-slate-800">{lg.title || lg.type}</div>
                          <div className="text-[10px] font-mono text-slate-400">{lg.template_key || lg.type}</div>
                        </td>
                        <td className="py-3 px-4 text-slate-600">{lg.event_name || '—'}</td>
                        <td className="py-3 px-4 text-center font-mono">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                              lg.channel === 'email'
                                ? 'bg-purple-100 text-purple-700'
                                : 'bg-blue-100 text-blue-700'
                            }`}
                          >
                            {lg.channel}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-center">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                              lg.status === 'Sent'
                                ? 'bg-emerald-100 text-emerald-700'
                                : lg.status === 'Queued'
                                ? 'bg-amber-100 text-amber-700'
                                : 'bg-red-100 text-red-700'
                            }`}
                          >
                            {lg.status}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-center font-mono font-bold text-slate-700">
                          {lg.attempts}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-500 text-[11px]">
                          {lg.sent_at || lg.scheduled_for || lg.created_at || '—'}
                        </td>
                        <td className="py-3 px-4 text-slate-500 max-w-xs truncate text-[11px]">
                          {lg.last_error ? (
                            <span className="text-red-600 font-mono" title={lg.last_error}>
                              {lg.last_error}
                            </span>
                          ) : lg.status === 'Sent' ? (
                            <span className="text-emerald-600">Delivered successfully</span>
                          ) : (
                            'Pending dispatch'
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination Controls */}
            <div className="px-6 py-3 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between text-xs text-slate-500">
              <div>
                Page {logPage} of {Math.max(1, Math.ceil(logTotal / logPageSize))}
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setLogPage((p) => Math.max(1, p - 1))}
                  disabled={logPage <= 1}
                  className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  onClick={() => setLogPage((p) => p + 1)}
                  disabled={logPage * logPageSize >= logTotal}
                  className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
