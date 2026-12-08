import { API_BASE_URL } from '../config';
import React, { useState, useEffect, useMemo } from 'react';
import {
  Calendar,
  MapPin,
  Box,
  Users,
  Layers,
  AlertTriangle,
  Truck,
  UserCheck,
  Ticket,
  Wallet,
  Award,
  CheckCircle2,
  Clock,
  TrendingUp,
  Download,
  Filter,
  FileText,
  Archive,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell
} from 'recharts';
import { todayISO, daysFromTodayISO } from '../utils/date';
import { apiFetch, formatINR, errText } from '../utils/api';

const COLORS = ['#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4', '#64748b'];

export default function ReportsView({ user }) {
  const [activeTab, setActiveTab] = useState('performance'); // 'performance' | 'attendees' | 'budget' | 'vendors' | 'operations'

  // Filter States
  const [datePreset, setDatePreset] = useState('All');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [selectedEventId, setSelectedEventId] = useState('');
  const [selectedVenueId, setSelectedVenueId] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');

  // Dropdown reference data
  const [eventsList, setEventsList] = useState([]);
  const [venuesList, setVenuesList] = useState([]);

  // Report Data States
  const [reportData, setReportData] = useState(null);
  const [reportHistory, setReportHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState(null);

  // Pagination State (50 items per page)
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 50;

  // Operations Tab Legacy Data
  const [legacySummary, setLegacySummary] = useState(null);
  const [vendorAssignments, setVendorAssignments] = useState([]);
  const [vendors, setVendors] = useState([]);
  const [attendeesList, setAttendeesList] = useState([]);
  const [financeSummary, setFinanceSummary] = useState(null);
  const [sponsorsList, setSponsorsList] = useState([]);

  // Handle Preset Changes
  const handlePresetChange = (preset) => {
    setDatePreset(preset);
    const today = todayISO();
    if (preset === '7D') {
      setFromDate(daysFromTodayISO(-7));
      setToDate(today);
    } else if (preset === '30D') {
      setFromDate(daysFromTodayISO(-30));
      setToDate(today);
    } else if (preset === '90D') {
      setFromDate(daysFromTodayISO(-90));
      setToDate(today);
    } else if (preset === '6M') {
      setFromDate(daysFromTodayISO(-180));
      setToDate(today);
    } else if (preset === '12M') {
      setFromDate(daysFromTodayISO(-365));
      setToDate(today);
    } else if (preset === 'All') {
      setFromDate('');
      setToDate('');
    }
  };

  // Build query string for reports
  const buildQuery = (format = 'json') => {
    const params = new URLSearchParams();
    if (fromDate) params.set('from', fromDate);
    if (toDate) params.set('to', toDate);
    if (selectedEventId) params.set('event_id', selectedEventId);
    if (selectedVenueId) params.set('venue_id', selectedVenueId);
    if (selectedCategory) params.set('category', selectedCategory);
    params.set('format', format);
    return params.toString();
  };

  // Fetch reference dropdown options (events, venues)
  useEffect(() => {
    const fetchDropdowns = async () => {
      try {
        const [evRes, vnRes] = await Promise.all([
          apiFetch(`${API_BASE_URL}/api/events`).catch(() => ({ ok: false })),
          apiFetch(`${API_BASE_URL}/api/venues`).catch(() => ({ ok: false }))
        ]);
        if (evRes && evRes.ok) setEventsList(await evRes.json());
        if (vnRes && vnRes.ok) setVenuesList(await vnRes.json());
      } catch (e) {
        console.error('Failed to load filter dropdowns', e);
      }
    };
    fetchDropdowns();
  }, []);

  // Fetch Report Data based on active tab
  const fetchActiveReport = async () => {
    setIsLoading(true);
    setError(null);
    setCurrentPage(1);

    try {
      if (activeTab === 'operations') {
        const [repRes, asRes, vnRes, atRes, finRes, spRes] = await Promise.all([
          apiFetch(`${API_BASE_URL}/api/reports/summary`),
          apiFetch(`${API_BASE_URL}/api/vendors/assignments`).catch(() => ({ ok: false })),
          apiFetch(`${API_BASE_URL}/api/vendors`).catch(() => ({ ok: false })),
          apiFetch(`${API_BASE_URL}/api/attendees`).catch(() => ({ ok: false })),
          apiFetch(`${API_BASE_URL}/api/finance/summary`).catch(() => ({ ok: false })),
          apiFetch(`${API_BASE_URL}/api/sponsors`).catch(() => ({ ok: false }))
        ]);
        if (repRes.ok) setLegacySummary(await repRes.json());
        if (asRes && asRes.ok) setVendorAssignments(await asRes.json());
        if (vnRes && vnRes.ok) setVendors(await vnRes.json());
        if (atRes && atRes.ok) setAttendeesList(await atRes.json());
        if (finRes && finRes.ok) setFinanceSummary(await finRes.json());
        if (spRes && spRes.ok) setSponsorsList(await spRes.json());
      } else {
        const typeMap = {
          performance: 'event_performance',
          attendees: 'attendees',
          budget: 'budget',
          vendors: 'vendor_performance'
        };
        const endpointType = typeMap[activeTab] || 'event_performance';
        const q = buildQuery('json');
        const res = await apiFetch(`${API_BASE_URL}/api/reports/${endpointType}?${q}`);
        if (!res.ok) {
          throw new Error(`Failed to load ${activeTab} report`);
        }
        const data = await res.json();
        setReportData(data);
      }

      // Also refresh recent reports history
      fetchHistory();
    } catch (err) {
      console.error(err);
      setError(errText(err, 'Failed to fetch report data.'));
    } finally {
      setIsLoading(false);
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/reports/history`);
      if (res.ok) {
        setReportHistory(await res.json());
      }
    } catch (e) {
      console.error('Failed to load report history', e);
    }
  };

  useEffect(() => {
    fetchActiveReport();
  }, [activeTab]);

  // File Download Helper with Content-Disposition
  const handleDownload = async (url, defaultName) => {
    setIsExporting(true);
    try {
      const res = await apiFetch(url);
      if (!res.ok) {
        throw new Error(`Export failed: ${res.statusText}`);
      }
      const disposition = res.headers.get('content-disposition');
      let filename = defaultName;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
        if (match && match[1]) {
          filename = match[1].replace(/['"]/g, '');
        }
      }
      const blob = await res.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(blobUrl);
      a.remove();
      // Refresh history table
      setTimeout(fetchHistory, 1000);
    } catch (err) {
      alert(err.message || 'Export error');
    } finally {
      setIsExporting(false);
    }
  };

  const downloadCurrentReport = (format) => {
    const typeMap = {
      performance: 'event_performance',
      attendees: 'attendees',
      budget: 'budget',
      vendors: 'vendor_performance'
    };
    const endpointType = typeMap[activeTab] || 'event_performance';
    const q = buildQuery(format);
    const defaultName = `${endpointType}_report.${format}`;
    handleDownload(`${API_BASE_URL}/api/reports/${endpointType}?${q}`, defaultName);
  };

  const exportAllZip = () => {
    const params = new URLSearchParams();
    if (fromDate) params.set('from', fromDate);
    if (toDate) params.set('to', toDate);
    handleDownload(`${API_BASE_URL}/api/reports/export-all?${params.toString()}`, 'all_reports.zip');
  };

  // Vendor contract lookup map for operations tab
  const vendorContractMap = useMemo(() => {
    const map = {};
    vendors.forEach((v) => {
      map[v.id] = v.contract_status || 'Active';
    });
    return map;
  }, [vendors]);

  // Paginated Rows for Active Report
  const currentRows = reportData?.rows || [];
  const totalRowsCount = currentRows.length;
  const totalPages = Math.ceil(totalRowsCount / pageSize) || 1;
  const pagedRows = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return currentRows.slice(start, start + pageSize);
  }, [currentRows, currentPage]);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Reports & Analytics</h1>
          <p className="text-sm text-slate-600 mt-1">
            Generate and export event performance, attendee registrations, budget, and vendor reports.
          </p>
        </div>

        {/* Global Export All Button */}
        <div className="flex items-center gap-2">
          <button
            onClick={exportAllZip}
            disabled={isExporting}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium shadow-xs transition-colors cursor-pointer min-h-[40px] disabled:opacity-50"
            title="Download ZIP archive containing all 4 CSV reports"
          >
            <Archive size={16} />
            <span>Export All Data (ZIP)</span>
          </button>
        </div>
      </div>

      {/* Tabs Bar */}
      <div className="flex border-b border-slate-200 overflow-x-auto gap-2 bg-white px-3 pt-2 rounded-t-xl shadow-2xs" tabIndex={0} role="region" aria-label="Report tabs">
        {[
          { key: 'performance', label: 'Event Performance', icon: Calendar },
          { key: 'attendees', label: 'Attendee Reports', icon: UserCheck },
          { key: 'budget', label: 'Budget Reports', icon: Wallet },
          { key: 'vendors', label: 'Vendor Performance', icon: Truck },
          { key: 'operations', label: 'Operations Overview', icon: Layers }
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center gap-2 py-3 px-4 text-sm font-semibold border-b-2 whitespace-nowrap cursor-pointer transition-colors min-h-[40px] ${
                isActive
                  ? 'border-blue-600 text-blue-600 bg-blue-50/50 rounded-t-lg'
                  : 'border-transparent text-slate-600 hover:text-slate-900 hover:bg-slate-50'
              }`}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Filter Control Bar (applicable to the 4 report tabs) */}
      {activeTab !== 'operations' && (
        <div className="bg-white p-4 sm:p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-700">
              <Filter size={16} className="text-blue-600" />
              <span>Filters</span>
            </div>

            {/* Date Preset Buttons */}
            <div className="flex flex-wrap gap-1.5">
              {['7D', '30D', '90D', '6M', '12M', 'All'].map((p) => (
                <button
                  key={p}
                  onClick={() => handlePresetChange(p)}
                  className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition-colors cursor-pointer min-h-[40px] flex items-center justify-center ${
                    datePreset === p
                      ? 'bg-blue-600 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {/* From Date */}
            <div>
              <label htmlFor="rep-from-date" className="block text-xs font-semibold text-slate-600 mb-1">From Date</label>
              <input
                id="rep-from-date"
                aria-label="From Date"
                type="date"
                value={fromDate}
                onChange={(e) => {
                  setFromDate(e.target.value);
                  setDatePreset('Custom');
                }}
                className="w-full text-base sm:text-sm border border-slate-300 rounded-lg p-2 min-h-[40px] focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            {/* To Date */}
            <div>
              <label htmlFor="rep-to-date" className="block text-xs font-semibold text-slate-600 mb-1">To Date</label>
              <input
                id="rep-to-date"
                aria-label="To Date"
                type="date"
                value={toDate}
                onChange={(e) => {
                  setToDate(e.target.value);
                  setDatePreset('Custom');
                }}
                className="w-full text-base sm:text-sm border border-slate-300 rounded-lg p-2 min-h-[40px] focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            {/* Event Filter */}
            <div>
              <label htmlFor="rep-event-filter" className="block text-xs font-semibold text-slate-600 mb-1">Event</label>
              <select
                id="rep-event-filter"
                aria-label="Filter by Event"
                value={selectedEventId}
                onChange={(e) => setSelectedEventId(e.target.value)}
                className="w-full text-base sm:text-sm border border-slate-300 rounded-lg p-2 min-h-[40px] focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
              >
                <option value="">All Events</option>
                {eventsList.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.name}
                  </option>
                ))}
              </select>
            </div>

            {/* Venue Filter */}
            <div>
              <label htmlFor="rep-venue-filter" className="block text-xs font-semibold text-slate-600 mb-1">Venue</label>
              <select
                id="rep-venue-filter"
                aria-label="Filter by Venue"
                value={selectedVenueId}
                onChange={(e) => setSelectedVenueId(e.target.value)}
                className="w-full text-base sm:text-sm border border-slate-300 rounded-lg p-2 min-h-[40px] focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
              >
                <option value="">All Venues</option>
                {venuesList.map((vn) => (
                  <option key={vn.id} value={vn.id}>
                    {vn.name}
                  </option>
                ))}
              </select>
            </div>

            {/* Category Filter */}
            <div>
              <label htmlFor="rep-cat-filter" className="block text-xs font-semibold text-slate-600 mb-1">Category</label>
              <select
                id="rep-cat-filter"
                aria-label="Filter by Category"
                value={selectedCategory}
                onChange={(e) => setSelectedCategory(e.target.value)}
                className="w-full text-base sm:text-sm border border-slate-300 rounded-lg p-2 min-h-[40px] focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
              >
                <option value="">All Categories</option>
                <option value="Academic">Academic</option>
                <option value="Technical">Technical</option>
                <option value="Cultural">Cultural</option>
                <option value="Sports">Sports</option>
                <option value="Workshop">Workshop</option>
                <option value="Seminar">Seminar</option>
                <option value="Conference">Conference</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
            <div className="flex items-center gap-2">
              <button
                onClick={fetchActiveReport}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold shadow-2xs transition-colors cursor-pointer min-h-[40px] flex items-center gap-1.5"
              >
                <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
                <span>Apply Filters</span>
              </button>
              <button
                onClick={() => {
                  setDatePreset('All');
                  setFromDate('');
                  setToDate('');
                  setSelectedEventId('');
                  setSelectedVenueId('');
                  setSelectedCategory('');
                }}
                className="px-3 py-2 text-slate-600 hover:text-slate-900 text-sm font-medium hover:bg-slate-100 rounded-lg transition-colors cursor-pointer min-h-[40px]"
              >
                Reset
              </button>
            </div>

            {/* Individual Export Buttons */}
            <div className="flex items-center gap-2">
              <button
                onClick={() => downloadCurrentReport('pdf')}
                disabled={isExporting || isLoading}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-sm font-semibold transition-colors cursor-pointer min-h-[40px] disabled:opacity-50"
                title="Download current report in PDF format"
              >
                <FileText size={16} className="text-red-600" />
                <span>Download PDF</span>
              </button>

              <button
                onClick={() => downloadCurrentReport('csv')}
                disabled={isExporting || isLoading}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-sm font-semibold transition-colors cursor-pointer min-h-[40px] disabled:opacity-50"
                title="Download current report in CSV format"
              >
                <Download size={16} className="text-emerald-600" />
                <span>Download CSV</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Error Alert */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-xl flex items-center gap-2">
          <AlertTriangle size={18} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Content Area */}
      {isLoading ? (
        <div className="p-16 text-center text-slate-400 font-medium text-base bg-white rounded-xl border border-slate-200">
          Loading report data...
        </div>
      ) : activeTab === 'operations' ? (
        /* ================= OPERATIONS OVERVIEW TAB ================= */
        <div className="space-y-6">
          {legacySummary ? (
            <>
              {/* Summary Stats Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex items-center gap-4">
                  <div className="w-12 h-12 rounded-full bg-blue-100 text-blue-600 flex items-center justify-center shrink-0">
                    <Calendar size={22} />
                  </div>
                  <div>
                    <div className="text-xs font-semibold uppercase text-slate-500">Total Events</div>
                    <div className="text-2xl font-bold text-slate-900 mt-0.5">
                      {legacySummary.total_events ?? 0}
                    </div>
                    <span className="text-xs text-blue-600 font-medium">
                      {legacySummary.upcoming_events ?? 0} upcoming
                    </span>
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex items-center gap-4">
                  <div className="w-12 h-12 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center shrink-0">
                    <MapPin size={22} />
                  </div>
                  <div>
                    <div className="text-xs font-semibold uppercase text-slate-500">Total Venues</div>
                    <div className="text-2xl font-bold text-slate-900 mt-0.5">
                      {legacySummary.total_venues ?? 0}
                    </div>
                    <span className="text-xs text-emerald-600 font-medium">
                      {legacySummary.available_venues ?? 0} available today
                    </span>
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex items-center gap-4">
                  <div className="w-12 h-12 rounded-full bg-purple-100 text-purple-600 flex items-center justify-center shrink-0">
                    <Box size={22} />
                  </div>
                  <div>
                    <div className="text-xs font-semibold uppercase text-slate-500">Total Resources</div>
                    <div className="text-2xl font-bold text-slate-900 mt-0.5">
                      {legacySummary.total_resources ?? 0}
                    </div>
                    <span className="text-xs text-purple-600 font-medium">
                      {legacySummary.available_resource_items ?? 0} / {legacySummary.total_resource_items ?? 0} items free
                    </span>
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-2xs flex items-center gap-4">
                  <div className="w-12 h-12 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center shrink-0">
                    <Users size={22} />
                  </div>
                  <div>
                    <div className="text-xs font-semibold uppercase text-slate-500">Registrations</div>
                    <div className="text-2xl font-bold text-slate-900 mt-0.5">
                      {legacySummary.registrations?.total ?? (legacySummary.total_attendees ?? 0)}
                    </div>
                    <span className="text-xs text-amber-600 font-medium">
                      {legacySummary.attendance?.checked_in ?? 0} checked in
                    </span>
                  </div>
                </div>
              </div>

              {/* Vendor Assignments Table */}
              <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
                <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between">
                  <h2 className="text-lg font-bold text-[#0b1f3a] flex items-center gap-2">
                    <Truck size={18} className="text-blue-600" />
                    <span>Vendor Partner Allocations</span>
                  </h2>
                  <span className="text-xs text-slate-500 font-medium">
                    {vendorAssignments.length} allocations
                  </span>
                </div>
                <div className="overflow-x-auto w-full" tabIndex={0} role="region" aria-label="Vendor partner allocations table">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-100 bg-slate-50 text-slate-600 font-semibold text-xs">
                        <th className="py-2.5 px-4">Vendor Company</th>
                        <th className="py-2.5 px-4">Category</th>
                        <th className="py-2.5 px-4">Event</th>
                        <th className="py-2.5 px-4">Date & Time</th>
                        <th className="py-2.5 px-4">Contract Status</th>
                        <th className="py-2.5 px-4">Service Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {vendorAssignments.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="py-6 text-center text-slate-400">
                            No vendor assignments found.
                          </td>
                        </tr>
                      ) : (
                        vendorAssignments.slice(0, 15).map((va) => {
                          const cStatus = vendorContractMap[va.vendor_id] || 'Active';
                          return (
                            <tr key={va.id} className="hover:bg-slate-50/60">
                              <td className="py-2.5 px-4 font-semibold text-slate-900">{va.company_name || va.vendor_name}</td>
                              <td className="py-2.5 px-4 text-slate-600">{va.service_category || 'Service Partner'}</td>
                              <td className="py-2.5 px-4 text-slate-800 font-medium">{va.event_name}</td>
                              <td className="py-2.5 px-4 text-slate-600 font-mono text-xs">{va.date || '—'}</td>
                              <td className="py-2.5 px-4">
                                <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-semibold ${
                                  cStatus === 'Active' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                                }`}>
                                  {cStatus}
                                </span>
                              </td>
                              <td className="py-2.5 px-4">
                                <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-700">
                                  {va.service_status || 'Assigned'}
                                </span>
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Financial Summary */}
              {financeSummary && (
                <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
                  <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                    <h2 className="text-lg font-bold text-[#0b1f3a] flex items-center gap-2">
                      <Wallet size={18} className="text-blue-600" />
                      <span>Financial Operations Summary</span>
                    </h2>
                    <span className="text-xs font-bold font-mono px-2.5 py-1 bg-blue-100 text-blue-800 rounded-full">
                      {financeSummary.utilization_percent ?? 0}% Utilized
                    </span>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                      <span className="text-xs text-slate-500 font-semibold uppercase">Total Budget</span>
                      <div className="text-lg font-bold text-slate-900 mt-0.5">{formatINR(financeSummary.total_budget)}</div>
                    </div>
                    <div className="p-3 bg-emerald-50/60 rounded-lg border border-emerald-100">
                      <span className="text-xs text-slate-500 font-semibold uppercase">Approved</span>
                      <div className="text-lg font-bold text-emerald-700 mt-0.5">{formatINR(financeSummary.approved_expenses)}</div>
                    </div>
                    <div className="p-3 bg-amber-50/60 rounded-lg border border-amber-100">
                      <span className="text-xs text-slate-500 font-semibold uppercase">Pending</span>
                      <div className="text-lg font-bold text-amber-700 mt-0.5">{formatINR(financeSummary.pending_expenses)}</div>
                    </div>
                    <div className="p-3 bg-purple-50/60 rounded-lg border border-purple-100">
                      <span className="text-xs text-slate-500 font-semibold uppercase">Remaining</span>
                      <div className="text-lg font-bold text-purple-700 mt-0.5">{formatINR(financeSummary.remaining_budget)}</div>
                    </div>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="p-8 text-center text-slate-400">No operations data available.</div>
          )}
        </div>
      ) : (
        /* ================= 4 DEDICATED REPORT TABS ================= */
        <div className="space-y-6">
          {/* Summary Stat Cards */}
          {reportData?.summary && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
              {activeTab === 'performance' && (
                <>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Events Count</span>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{reportData.summary.total_events}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Expected Attendees</span>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{reportData.summary.total_expected_attendees}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Registered</span>
                    <div className="text-2xl font-bold text-blue-600 mt-1">{reportData.summary.total_registered}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Checked In</span>
                    <div className="text-2xl font-bold text-emerald-600 mt-1">{reportData.summary.total_checked_in}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Attendance Rate</span>
                    <div className="text-2xl font-bold text-purple-600 mt-1">{reportData.summary.attendance_rate_pct}%</div>
                  </div>
                </>
              )}

              {activeTab === 'attendees' && (
                <>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Total Registrations</span>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{reportData.summary.total_registrations}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Confirmed</span>
                    <div className="text-2xl font-bold text-emerald-600 mt-1">{reportData.summary.confirmed}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Cancelled</span>
                    <div className="text-2xl font-bold text-red-600 mt-1">{reportData.summary.cancelled}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Checked In</span>
                    <div className="text-2xl font-bold text-blue-600 mt-1">{reportData.summary.checked_in}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Attendance Rate</span>
                    <div className="text-2xl font-bold text-purple-600 mt-1">{reportData.summary.attendance_rate_pct}%</div>
                  </div>
                </>
              )}

              {activeTab === 'budget' && (
                <>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Total Budget</span>
                    <div className="text-xl font-bold text-slate-900 mt-1">{formatINR(reportData.summary.total_budget)}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Approved Spend</span>
                    <div className="text-xl font-bold text-emerald-600 mt-1">{formatINR(reportData.summary.total_approved)}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Pending Spend</span>
                    <div className="text-xl font-bold text-amber-600 mt-1">{formatINR(reportData.summary.total_pending)}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Remaining</span>
                    <div className="text-xl font-bold text-purple-600 mt-1">{formatINR(reportData.summary.total_remaining)}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Budget Utilized</span>
                    <div className="text-xl font-bold text-blue-600 mt-1">{reportData.summary.utilization_pct}%</div>
                  </div>
                </>
              )}

              {activeTab === 'vendors' && (
                <>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Total Vendors</span>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{reportData.summary.total_vendors}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Assignments</span>
                    <div className="text-2xl font-bold text-blue-600 mt-1">{reportData.summary.total_assignments}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Confirmed Rate</span>
                    <div className="text-2xl font-bold text-emerald-600 mt-1">{reportData.summary.confirmed_pct}%</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Expense Claims</span>
                    <div className="text-2xl font-bold text-amber-600 mt-1">{reportData.summary.total_expense_requests}</div>
                  </div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                    <span className="text-xs font-semibold text-slate-500 uppercase">Approved Amount</span>
                    <div className="text-xl font-bold text-purple-600 mt-1">{formatINR(reportData.summary.total_approved_amount)}</div>
                  </div>
                </>
              )}
            </div>
          )}

          {/* 1 Visualization Chart Per Tab */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
            <h2 className="text-base font-bold text-slate-800 mb-4">
              {activeTab === 'performance' && 'Event Attendance: Expected vs Checked In'}
              {activeTab === 'attendees' && 'Registrations by Attendee Category'}
              {activeTab === 'budget' && 'Event Budget vs Approved Expenditures'}
              {activeTab === 'vendors' && 'Vendor Partner Assignments & Expense Requests'}
            </h2>

            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                {activeTab === 'performance' ? (
                  <BarChart data={(reportData?.rows || []).slice(0, 10)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="event" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="expected_attendees" name="Expected" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="checked_in" name="Checked In" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  </BarChart>
                ) : activeTab === 'attendees' ? (
                  <BarChart
                    data={Object.entries(reportData?.summary?.by_category || {}).map(([cat, count]) => ({
                      category: cat,
                      count
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Registrations" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                ) : activeTab === 'budget' ? (
                  <BarChart data={(reportData?.rows || []).slice(0, 8)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="event" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => formatINR(val)} />
                    <Legend />
                    <Bar dataKey="total_budget" name="Budget" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="approved" name="Approved" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="remaining" name="Remaining" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                ) : (
                  <BarChart data={(reportData?.rows || []).slice(0, 10)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="vendor" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="assignments" name="Assignments" fill="#6366f1" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="expense_requests" name="Expenses Submitted" fill="#ec4899" radius={[4, 4, 0, 0]} />
                  </BarChart>
                )}
              </ResponsiveContainer>
            </div>
          </div>

          {/* Paginated Data Table (50 items/page) */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="p-4 sm:p-5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-[#0b1f3a]">{reportData?.title || 'Report Table'}</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Showing {Math.min(totalRowsCount, (currentPage - 1) * pageSize + 1)} to{' '}
                  {Math.min(totalRowsCount, currentPage * pageSize)} of {totalRowsCount} records
                </p>
              </div>

              {/* Pagination Controls */}
              {totalPages > 1 && (
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                    disabled={currentPage === 1}
                    className="p-1.5 border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer min-h-[40px] min-w-[40px] flex items-center justify-center"
                    aria-label="Previous page"
                  >
                    <ChevronLeft size={16} />
                  </button>
                  <span className="text-xs font-semibold text-slate-600 px-2">
                    Page {currentPage} of {totalPages}
                  </span>
                  <button
                    onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                    disabled={currentPage === totalPages}
                    className="p-1.5 border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer min-h-[40px] min-w-[40px] flex items-center justify-center"
                    aria-label="Next page"
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              )}
            </div>

            <div className="overflow-x-auto w-full" tabIndex={0} role="region" aria-label="Report data table">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50 text-slate-600 font-semibold text-xs">
                    {(reportData?.columns || []).map((col, idx) => (
                      <th key={idx} className="py-2.5 px-3 whitespace-nowrap">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {pagedRows.length === 0 ? (
                    <tr>
                      <td colSpan={(reportData?.columns || []).length || 5} className="py-8 text-center text-slate-400">
                        No records match the selected filter criteria.
                      </td>
                    </tr>
                  ) : (
                    pagedRows.map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-slate-50/70 transition-colors">
                        {activeTab === 'performance' && (
                          <>
                            <td className="py-2.5 px-3 font-semibold text-slate-900">{row.event}</td>
                            <td className="py-2.5 px-3 text-slate-600 font-mono">{row.date}</td>
                            <td className="py-2.5 px-3 text-slate-700">{row.category}</td>
                            <td className="py-2.5 px-3 text-slate-600">{row.venue}</td>
                            <td className="py-2.5 px-3">
                              <span className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                                row.status === 'Completed' ? 'bg-slate-100 text-slate-700' :
                                row.status === 'Active' ? 'bg-emerald-100 text-emerald-700' :
                                row.status === 'Cancelled' ? 'bg-red-100 text-red-700' : 'bg-blue-100 text-blue-700'
                              }`}>
                                {row.status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-right font-mono">{row.expected_attendees}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-blue-600 font-semibold">{row.registered}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-emerald-600 font-semibold">{row.checked_in}</td>
                            <td className="py-2.5 px-3 text-right font-mono">{row.attendance_rate_pct}%</td>
                            <td className="py-2.5 px-3 text-right font-mono">{formatINR(row.budget)}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-emerald-700 font-semibold">{formatINR(row.approved_expenses)}</td>
                            <td className="py-2.5 px-3 text-right font-mono">{row.utilization_pct}%</td>
                            <td className="py-2.5 px-3 text-right font-mono">{formatINR(row.sponsorship)}</td>
                            <td className="py-2.5 px-3 text-right font-mono">{formatINR(row.cost_per_attendee)}</td>
                          </>
                        )}

                        {activeTab === 'attendees' && (
                          <>
                            <td className="py-2.5 px-3 font-mono font-semibold text-blue-700">{row.ticket_id}</td>
                            <td className="py-2.5 px-3 font-semibold text-slate-900">{row.name}</td>
                            <td className="py-2.5 px-3 text-slate-600">{row.email}</td>
                            <td className="py-2.5 px-3">
                              <span className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded text-[11px] font-medium">
                                {row.category}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-slate-800 font-medium">{row.event}</td>
                            <td className="py-2.5 px-3">
                              <span className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                                row.registration_status === 'Confirmed' ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'
                              }`}>
                                {row.registration_status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 font-mono text-slate-500">{row.registered_at?.slice(0, 16) || '—'}</td>
                            <td className="py-2.5 px-3 font-mono text-slate-600 font-semibold">{row.checked_in_at?.slice(0, 16) || '—'}</td>
                          </>
                        )}

                        {activeTab === 'budget' && (
                          <>
                            <td className="py-2.5 px-3 font-semibold text-slate-900">{row.event}</td>
                            <td className="py-2.5 px-3 text-right font-mono font-semibold">{formatINR(row.total_budget)}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-emerald-600 font-semibold">{formatINR(row.approved)}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-amber-600">{formatINR(row.pending)}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-red-600">{formatINR(row.rejected)}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-purple-600 font-semibold">{formatINR(row.remaining)}</td>
                            <td className="py-2.5 px-3 text-right font-mono">{row.utilization_pct}%</td>
                            <td className="py-2.5 px-3 text-right font-mono">{formatINR(row.sponsorship_total)}</td>
                            <td className="py-2.5 px-3 text-right font-mono text-emerald-600">{formatINR(row.sponsorship_received)}</td>
                            <td className="py-2.5 px-3 text-slate-500 max-w-xs truncate" title={row.category_expenses}>{row.category_expenses || '—'}</td>
                          </>
                        )}

                        {activeTab === 'vendors' && (
                          <>
                            <td className="py-2.5 px-3 font-semibold text-slate-900">{row.vendor}</td>
                            <td className="py-2.5 px-3 text-slate-600">{row.services}</td>
                            <td className="py-2.5 px-3 text-center font-mono font-semibold text-blue-700">{row.assignments}</td>
                            <td className="py-2.5 px-3 text-center font-mono text-emerald-600">{row.confirmed_pct}%</td>
                            <td className="py-2.5 px-3 text-center font-mono text-blue-600">{row.completed_pct}%</td>
                            <td className="py-2.5 px-3 text-center font-mono">{row.expense_requests}</td>
                            <td className="py-2.5 px-3 text-center font-mono text-purple-600">{row.approved_pct}%</td>
                            <td className="py-2.5 px-3 text-right font-mono font-bold">{formatINR(row.approved_amount)}</td>
                            <td className="py-2.5 px-3 text-center">
                              <span className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                                row.contract_status === 'Active' ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'
                              }`}>
                                {row.contract_status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-center font-mono text-slate-600">{(row.days_left !== '' && row.days_left !== null && row.days_left !== undefined) ? row.days_left : '—'}</td>
                          </>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination Controls at Bottom */}
            {totalPages > 1 && (
              <div className="p-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span>Page {currentPage} of {totalPages}</span>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                    disabled={currentPage === 1}
                    className="px-3 py-1.5 border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer min-h-[40px] flex items-center justify-center"
                  >
                    Previous
                  </button>
                  <button
                    onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                    disabled={currentPage === totalPages}
                    className="px-3 py-1.5 border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer min-h-[40px] flex items-center justify-center"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ================= RECENT GENERATED REPORTS TABLE ================= */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Clock size={18} className="text-blue-600" />
            <h2 className="text-base font-bold text-[#0b1f3a]">Recent Generated Reports</h2>
          </div>
          <button
            onClick={fetchHistory}
            className="text-xs text-blue-600 hover:text-blue-800 font-medium cursor-pointer min-h-[40px] flex items-center"
          >
            Refresh History
          </button>
        </div>

        <div className="overflow-x-auto w-full" tabIndex={0} role="region" aria-label="Recent reports history table">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-slate-600 font-semibold text-xs">
                <th className="py-2.5 px-4">Report Name</th>
                <th className="py-2.5 px-4">Type</th>
                <th className="py-2.5 px-4 text-center">Format</th>
                <th className="py-2.5 px-4">Generated By</th>
                <th className="py-2.5 px-4">Date & Time</th>
                <th className="py-2.5 px-4 text-right">Size</th>
                <th className="py-2.5 px-4 text-center">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {reportHistory.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-slate-400">
                    No reports generated yet. Click 'Download PDF', 'Download CSV', or 'Export All Data' to generate.
                  </td>
                </tr>
              ) : (
                reportHistory.map((rh) => (
                  <tr key={rh.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-2.5 px-4 font-semibold text-slate-900">{rh.name}</td>
                    <td className="py-2.5 px-4 text-slate-600">{rh.type}</td>
                    <td className="py-2.5 px-4 text-center">
                      <span className={`inline-flex px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        rh.format === 'pdf' ? 'bg-red-100 text-red-700' :
                        rh.format === 'csv' ? 'bg-emerald-100 text-emerald-700' : 'bg-blue-100 text-blue-700'
                      }`}>
                        {rh.format}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-slate-600">{rh.generated_by || 'System'}</td>
                    <td className="py-2.5 px-4 text-slate-500 font-mono">{rh.generated_at?.slice(0, 16) || '—'}</td>
                    <td className="py-2.5 px-4 text-right font-mono text-slate-600">
                      {rh.size ? `${(rh.size / 1024).toFixed(1)} KB` : '—'}
                    </td>
                    <td className="py-2.5 px-4 text-center">
                      <button
                        onClick={() => handleDownload(`${API_BASE_URL}/api/reports/history/${rh.id}/download`, rh.name)}
                        className="px-2.5 py-1 text-xs font-semibold text-blue-600 hover:text-blue-800 hover:bg-blue-50 rounded transition-colors cursor-pointer min-h-[40px] flex items-center justify-center"
                      >
                        Download
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
