import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import {
  UserCheck,
  Search,
  Download,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Clock,
  RefreshCw,
  Calendar,
  Users,
  Filter,
  ArrowLeft,
  X,
  Ticket,
  Camera
} from 'lucide-react';
import QRScanner from './QRScanner';
import { todayISO } from '../utils/date';
import { apiFetch } from '../utils/api';

const API_CHECK_IN = `${API_BASE_URL}/api/attendance/check-in`;
const API_RECORDS = `${API_BASE_URL}/api/attendance/records`;
const API_STATS = `${API_BASE_URL}/api/attendance/stats`;
const API_EVENTS = `${API_BASE_URL}/api/events`;

const errText = (detail, fallback = 'Operation failed.') => {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join(', ');
  if (typeof detail === 'object' && detail?.message) return detail.message;
  return fallback;
};

export default function AttendanceView({ initialEventId = null, onClearInitialEvent, user }) {
  const [ticketInput, setTicketInput] = useState('');
  const [checkingIn, setCheckingIn] = useState(false);
  const [checkInResult, setCheckInResult] = useState(null); // { type: 'success' | 'already' | 'error', data: ... }
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [usedCamera, setUsedCamera] = useState(false);
  
  const [events, setEvents] = useState([]);
  const [selectedEventId, setSelectedEventId] = useState(initialEventId ? String(initialEventId) : '');

  useEffect(() => {
    if (initialEventId) {
      setSelectedEventId(String(initialEventId));
    }
  }, [initialEventId]);
  const [records, setRecords] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 50;
  const [loadingRecords, setLoadingRecords] = useState(false);
  
  const [stats, setStats] = useState({
    total_registered: 0,
    checked_in: 0,
    cancelled: 0,
    absent: 0,
    attendance_rate: 0
  });
  const [loadingStats, setLoadingStats] = useState(false);

  // Load events
  useEffect(() => {
    apiFetch(API_EVENTS)
      .then((res) => (res.ok ? res.json() : []))
      .then((data) => setEvents(data))
      .catch((err) => console.error('Failed to load events', err));
  }, []);

  // Fetch records & stats whenever selectedEventId changes
  const fetchRecordsAndStats = async () => {
    setLoadingRecords(true);
    setLoadingStats(true);
    try {
      const recordsUrl = selectedEventId
        ? `${API_RECORDS}?event_id=${selectedEventId}`
        : API_RECORDS;
      const recRes = await apiFetch(recordsUrl);
      if (recRes.ok) {
        const recData = await recRes.json();
        setRecords(recData);
      }

      const statsUrl = selectedEventId
        ? `${API_STATS}?event_id=${selectedEventId}`
        : API_STATS;
      const statsRes = await apiFetch(statsUrl);
      if (statsRes.ok) {
        const statsData = await statsRes.json();
        setStats(statsData);
      }
    } catch (err) {
      console.error('Error fetching attendance data:', err);
    } finally {
      setLoadingRecords(false);
      setLoadingStats(false);
    }
  };

  useEffect(() => {
    fetchRecordsAndStats();
  }, [selectedEventId]);

  // Handle Check In
  const handleCheckIn = async (e, overrideTicketId) => {
    if (e && e.preventDefault) e.preventDefault();
    const rawId = overrideTicketId !== undefined ? overrideTicketId : ticketInput;
    const cleanId = (rawId || '').trim().toUpperCase();
    if (!cleanId) return;

    setTicketInput(cleanId);
    setCheckingIn(true);
    setCheckInResult(null);

    try {
      const res = await apiFetch(API_CHECK_IN, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ticket_id: cleanId })
      });

      const data = await res.json().catch(() => ({}));

      if (res.status === 201 || res.status === 200) {
        setCheckInResult({
          type: 'success',
          data: {
            attendee_name: data.attendee_name,
            email: data.email,
            ticket_id: data.ticket_id,
            checked_in_at: data.checked_in_at,
            event_name: data.event_name,
            category: data.category
          }
        });
        fetchRecordsAndStats();
      } else if (res.status === 409) {
        setCheckInResult({
          type: 'already',
          data: {
            attendee_name: data.attendee_name,
            email: data.email,
            ticket_id: data.ticket_id,
            previous_check_in: data.previous_check_in,
            message: data.detail || 'Already Checked In'
          }
        });
      } else {
        setCheckInResult({
          type: 'error',
          data: {
            message: errText(data.detail, 'Check-in failed. Please verify the ticket ID.')
          }
        });
      }
    } catch (err) {
      setCheckInResult({
        type: 'error',
        data: { message: 'Connection error while checking in.' }
      });
    } finally {
      setCheckingIn(false);
    }
  };

  const handleScan = (scannedCode) => {
    const cleanCode = (scannedCode || '').trim().toUpperCase();
    setTicketInput(cleanCode);
    setIsCameraActive(false);
    setUsedCamera(true);
    handleCheckIn(null, cleanCode);
  };

  const handleScanNext = () => {
    setTicketInput('');
    setCheckInResult(null);
    if (usedCamera) {
      setIsCameraActive(true);
    }
  };

  // Export CSV
  const handleExportCSV = () => {
    if (records.length === 0) {
      alert('No records to export.');
      return;
    }

    const headers = ['#', 'Name', 'Email', 'Ticket ID', 'Event', 'Check-in Time', 'Status'];
    const rows = records.map((r, i) => [
      i + 1,
      `"${(r.full_name || r.name || '').replace(/"/g, '""')}"`,
      `"${(r.email || '').replace(/"/g, '""')}"`,
      `"${(r.ticket_id || '').replace(/"/g, '""')}"`,
      `"${(r.event_name || '').replace(/"/g, '""')}"`,
      `"${(r.check_in_time || r.checked_in_at || '').replace(/"/g, '""')}"`,
      `"${(r.status || 'Checked In').replace(/"/g, '""')}"`
    ]);

    const csvContent = [headers.join(','), ...rows.map((e) => e.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.setAttribute('href', url);
    link.setAttribute('download', `Attendance_Records_${todayISO()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Filtered records
  const filteredRecords = records.filter((r) => {
    const q = searchQuery.toLowerCase().trim();
    if (!q) return true;
    const name = (r.full_name || r.name || '').toLowerCase();
    const email = (r.email || '').toLowerCase();
    const ticketId = (r.ticket_id || '').toLowerCase();
    const eventName = (r.event_name || '').toLowerCase();
    return name.includes(q) || email.includes(q) || ticketId.includes(q) || eventName.includes(q);
  });

  const totalPages = Math.ceil(filteredRecords.length / pageSize) || 1;
  const pagedRecords = filteredRecords.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  // Calculate Donut angles
  const totalReg = stats.total_registered || 0;
  const cancelled = stats.cancelled || 0;
  const activeReg = stats.active_registrations ?? Math.max(0, totalReg - cancelled);
  const checkedIn = stats.checked_in || 0;
  const absent = stats.absent ?? Math.max(0, activeReg - checkedIn);
  const attendanceRate = stats.attendance_rate ?? (activeReg > 0 ? Number(((checkedIn / activeReg) * 100).toFixed(1)) : 0);

  let donutGradient = 'conic-gradient(#e2e8f0 0deg 360deg)';
  if (totalReg > 0) {
    const pctChecked = (checkedIn / totalReg) * 100;
    const pctAbsent = (absent / totalReg) * 100;
    const degChecked = (pctChecked / 100) * 360;
    const degAbsent = degChecked + (pctAbsent / 100) * 360;
    donutGradient = `conic-gradient(#16a34a 0deg ${degChecked}deg, #2563eb ${degChecked}deg ${degAbsent}deg, #dc2626 ${degAbsent}deg 360deg)`;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Attendance & Check-in</h1>
          <p className="text-slate-600 text-sm mt-1">
            Real-time event check-in, live attendee tracking and attendance statistics.
          </p>
        </div>

        {/* Global Event Filter */}
        <div className="flex items-center gap-3">
          <label htmlFor="att-event-filter" className="text-sm font-medium text-slate-600 flex items-center gap-1.5 whitespace-nowrap">
            <Filter className="w-4 h-4 text-slate-400" /> Filter Event:
          </label>
          <select
            id="att-event-filter"
            aria-label="Filter Event"
            value={selectedEventId}
            onChange={(e) => setSelectedEventId(e.target.value)}
            className="px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500 shadow-sm min-w-[200px]"
          >
            <option value="">All Events</option>
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>
                {ev.name} ({ev.date})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* 6 Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {/* Total Registered */}
        <div className="bg-blue-50 border border-blue-100 rounded-xl p-4 flex items-center gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-blue-100 flex items-center justify-center shrink-0">
            <Users className="w-6 h-6 text-blue-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Total Registered
            </div>
            <div className="text-2xl font-bold text-blue-700 mt-0.5">{totalReg}</div>
          </div>
        </div>

        {/* Active Registrations */}
        <div className="bg-indigo-50 border border-indigo-100 rounded-xl p-4 flex items-center gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-indigo-100 flex items-center justify-center shrink-0">
            <CheckCircle className="w-6 h-6 text-indigo-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Active Registrations
            </div>
            <div className="text-2xl font-bold text-indigo-700 mt-0.5">{activeReg}</div>
          </div>
        </div>

        {/* Checked In */}
        <div className="bg-green-50 border border-green-100 rounded-xl p-4 flex items-center gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-green-100 flex items-center justify-center shrink-0">
            <UserCheck className="w-6 h-6 text-green-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Checked In
            </div>
            <div className="text-2xl font-bold text-green-700 mt-0.5">{checkedIn}</div>
          </div>
        </div>

        {/* Not Checked In */}
        <div className="bg-amber-50 border border-amber-100 rounded-xl p-4 flex items-center gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-amber-100 flex items-center justify-center shrink-0">
            <Clock className="w-6 h-6 text-amber-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Not Checked In
            </div>
            <div className="text-2xl font-bold text-amber-700 mt-0.5">{absent}</div>
          </div>
        </div>

        {/* Cancelled */}
        <div className="bg-orange-50 border border-orange-100 rounded-xl p-4 flex items-center gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-orange-100 flex items-center justify-center shrink-0">
            <XCircle className="w-6 h-6 text-orange-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Cancelled
            </div>
            <div className="text-2xl font-bold text-orange-700 mt-0.5">{cancelled}</div>
          </div>
        </div>

        {/* Attendance Rate */}
        <div className="bg-purple-50 border border-purple-100 rounded-xl p-4 flex items-center gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-purple-100 flex items-center justify-center shrink-0">
            <CheckCircle className="w-6 h-6 text-purple-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Attendance Rate
            </div>
            <div className="text-2xl font-bold text-purple-700 mt-0.5">
              {attendanceRate}%
            </div>
          </div>
        </div>
      </div>

      {/* Check-In Section & Donut Chart Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Check-in Box (7 cols) */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Ticket className="w-5 h-5 text-blue-600" />
              <h2 className="text-lg font-bold text-slate-800">Check-in Terminal</h2>
            </div>
            <p className="text-sm text-slate-500 mb-6">
              Enter or scan the attendee's Ticket ID (e.g. EVT1001) to verify and confirm their arrival.
            </p>

            {/* Check-in Input Form */}
            <form
              onSubmit={(e) => {
                setUsedCamera(false);
                handleCheckIn(e);
              }}
              className="flex flex-wrap sm:flex-nowrap gap-3 mb-6"
            >
              <div className="relative flex-1 min-w-[200px]">
                <input
                  type="text"
                  placeholder="Enter Ticket ID (e.g. EVT1001)..."
                  value={ticketInput}
                  onChange={(e) => setTicketInput(e.target.value)}
                  disabled={checkingIn}
                  className="w-full pl-4 pr-10 py-3 bg-slate-50 border border-slate-300 rounded-lg text-slate-800 font-medium placeholder-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 transition-all text-base"
                />
                {ticketInput && (
                  <button
                    type="button"
                    onClick={() => setTicketInput('')}
                    className="absolute right-3 top-3.5 text-slate-400 hover:text-slate-600"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
              </div>
              <button
                type="button"
                onClick={() => {
                  setCheckInResult(null);
                  setIsCameraActive((prev) => !prev);
                }}
                className={`px-4 py-3 rounded-lg text-sm font-semibold border transition-all flex items-center gap-1.5 shrink-0 cursor-pointer ${
                  isCameraActive
                    ? 'bg-amber-50 text-amber-800 border-amber-300 hover:bg-amber-100'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50 shadow-xs'
                }`}
              >
                <Camera size={18} className={isCameraActive ? 'text-amber-600' : 'text-blue-600'} />
                <span>{isCameraActive ? 'Close camera' : 'Scan with camera'}</span>
              </button>
              <button
                type="submit"
                disabled={checkingIn || !ticketInput.trim()}
                className="px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium rounded-lg shadow-sm transition-all flex items-center gap-2 shrink-0 cursor-pointer text-base"
              >
                {checkingIn ? (
                  <RefreshCw className="w-4 h-4 animate-spin" />
                ) : (
                  <UserCheck className="w-4 h-4" />
                )}
                Check In
              </button>
            </form>

            {/* Camera Box */}
            {isCameraActive && (
              <div className="mb-6">
                <QRScanner
                  onScan={handleScan}
                  onClose={() => setIsCameraActive(false)}
                />
              </div>
            )}
          </div>

          {/* Result Panels */}
          <div>
            {checkInResult?.type === 'success' && (
              <div className="p-5 bg-green-50 border border-green-200 rounded-xl text-green-900 animate-fadeIn">
                <div className="flex items-start justify-between">
                  <div className="flex items-start gap-3">
                    <CheckCircle className="w-6 h-6 text-green-600 shrink-0 mt-0.5" />
                    <div>
                      <h3 className="font-bold text-base text-green-800">Check-in Successful!</h3>
                      <div className="grid grid-cols-2 gap-x-6 gap-y-1 mt-2 text-sm text-green-950">
                        <div>
                          <span className="text-slate-500 text-xs">Name:</span>{' '}
                          <span className="font-semibold">{checkInResult.data.attendee_name}</span>
                        </div>
                        <div>
                          <span className="text-slate-500 text-xs">Ticket:</span>{' '}
                          <span className="font-mono font-semibold">{checkInResult.data.ticket_id}</span>
                        </div>
                        <div>
                          <span className="text-slate-500 text-xs">Email:</span>{' '}
                          <span>{checkInResult.data.email}</span>
                        </div>
                        <div>
                          <span className="text-slate-500 text-xs">Time:</span>{' '}
                          <span className="font-mono">{checkInResult.data.checked_in_at}</span>
                        </div>
                        {checkInResult.data.category && (
                          <div>
                            <span className="text-slate-500 text-xs">Category:</span>{' '}
                            <span className="font-medium">{checkInResult.data.category}</span>
                          </div>
                        )}
                        {checkInResult.data.event_name && (
                          <div>
                            <span className="text-slate-500 text-xs">Event:</span>{' '}
                            <span className="font-medium">{checkInResult.data.event_name}</span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                  <button
                    onClick={handleScanNext}
                    className="px-4 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg text-sm font-medium shadow-sm transition-all"
                  >
                    Scan Next
                  </button>
                </div>
              </div>
            )}

            {checkInResult?.type === 'already' && (
              <div className="p-5 bg-red-50 border border-red-200 rounded-xl text-red-900 animate-fadeIn">
                <div className="flex items-start justify-between">
                  <div className="flex items-start gap-3">
                    <AlertTriangle className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
                    <div>
                      <h3 className="font-bold text-base text-red-800">Already Checked In</h3>
                      <p className="text-sm text-red-950 mt-1">
                        Attendee <span className="font-semibold">{checkInResult.data.attendee_name}</span> (Ticket ID:{' '}
                        <span className="font-mono font-semibold">{checkInResult.data.ticket_id}</span>) was already checked in on:
                      </p>
                      <p className="text-sm font-mono font-bold text-red-700 mt-1">
                        {checkInResult.data.previous_check_in}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={handleScanNext}
                    className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded-lg text-sm font-medium transition-all"
                  >
                    Back to Scan
                  </button>
                </div>
              </div>
            )}

            {checkInResult?.type === 'error' && (
              <div className="p-5 bg-red-50 border border-red-200 rounded-xl text-red-900 animate-fadeIn">
                <div className="flex items-start justify-between">
                  <div className="flex items-start gap-3">
                    <XCircle className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
                    <div>
                      <h3 className="font-bold text-base text-red-800">Check-in Rejected</h3>
                      <p className="text-sm text-red-950 mt-1">{checkInResult.data.message}</p>
                    </div>
                  </div>
                  <button
                    onClick={handleScanNext}
                    className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded-lg text-sm font-medium transition-all"
                  >
                    Back to Scan
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right: Statistics & Donut Chart (5 cols) */}
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-800 mb-1">Attendance Breakdown</h2>
            <p className="text-sm text-slate-500 mb-6">
              Overview for {selectedEventId ? 'selected event' : 'all events combined'}.
            </p>

            {/* Donut container */}
            <div className="flex flex-col sm:flex-row items-center justify-center gap-6 my-4">
              <div
                className="w-40 h-40 rounded-full flex items-center justify-center shadow-inner relative transition-all"
                style={{ background: donutGradient }}
              >
                {/* Center hole */}
                <div className="w-24 h-24 bg-white rounded-full flex flex-col items-center justify-center shadow-sm">
                  <span className="text-2xl font-bold text-slate-800">{attendanceRate}%</span>
                  <span className="text-[11px] font-semibold text-slate-600 uppercase tracking-wider">
                    Attended
                  </span>
                </div>
              </div>

              {/* Legend */}
              <div className="space-y-2.5 text-sm">
                <div className="flex items-center gap-2">
                  <span className="w-3.5 h-3.5 rounded bg-green-600 shrink-0"></span>
                  <span className="text-slate-700">Checked In:</span>
                  <span className="font-semibold text-slate-800 ml-auto">{checkedIn}</span>
                  <span className="text-xs text-slate-600">
                    ({totalReg > 0 ? ((checkedIn / totalReg) * 100).toFixed(1) : 0}%)
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-3.5 h-3.5 rounded bg-blue-600 shrink-0"></span>
                  <span className="text-slate-700">Not Checked In:</span>
                  <span className="font-semibold text-slate-800 ml-auto">{absent}</span>
                  <span className="text-xs text-slate-600">
                    ({totalReg > 0 ? ((absent / totalReg) * 100).toFixed(1) : 0}%)
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-3.5 h-3.5 rounded bg-red-600 shrink-0"></span>
                  <span className="text-slate-700">Cancelled:</span>
                  <span className="font-semibold text-slate-800 ml-auto">{cancelled}</span>
                  <span className="text-xs text-slate-600">
                    ({totalReg > 0 ? ((cancelled / totalReg) * 100).toFixed(1) : 0}%)
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span>Total Registration Base:</span>
            <span className="font-bold text-slate-700">{totalReg} attendees</span>
          </div>
        </div>
      </div>

      {/* Attendance Records Table */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-sm">
        {/* Table header bar */}
        <div className="p-4 sm:p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-slate-800">Attendance Records</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Showing {filteredRecords.length} of {records.length} checked-in attendees
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Search Input */}
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Search attendee, ticket..."
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setCurrentPage(1);
                }}
                className="pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-700 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 w-60 min-h-[40px]"
              />
            </div>

            {/* Export CSV Button */}
            <button
              onClick={handleExportCSV}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-lg shadow-sm transition-all flex items-center gap-2"
            >
              <Download className="w-4 h-4" />
              Export CSV
            </button>
          </div>
        </div>

        {/* Table */}
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Attendance records table">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600">
                <th className="py-3 px-4 w-12 text-center">#</th>
                <th className="py-3 px-4">Attendee Name</th>
                <th className="py-3 px-4">Email Address</th>
                <th className="py-3 px-4">Ticket ID</th>
                <th className="py-3 px-4">Event</th>
                <th className="py-3 px-4">Check-in Time</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm text-slate-700">
              {pagedRecords.length === 0 ? (
                <tr>
                  <td colSpan="7" className="py-8 text-center text-slate-400">
                    {loadingRecords ? 'Loading records...' : 'No check-in records found.'}
                  </td>
                </tr>
              ) : (
                pagedRecords.map((r, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 text-center text-slate-400 text-xs">{(currentPage - 1) * pageSize + idx + 1}</td>
                    <td className="py-3 px-4 font-semibold text-slate-800">
                      {r.full_name || r.name}
                    </td>
                    <td className="py-3 px-4 text-slate-600">{r.email}</td>
                    <td className="py-3 px-4">
                      <span className="font-mono text-xs font-semibold text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                        {r.ticket_id}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-700">{r.event_name || '—'}</td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-600">
                      {r.check_in_time || r.checked_in_at}
                    </td>
                    <td className="py-3 px-4">
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-green-100 text-green-700">
                        <span className="w-1.5 h-1.5 rounded-full bg-green-600"></span>
                        {r.status || 'Checked In'}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {totalPages > 1 && (
          <div className="p-4 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {currentPage} of {totalPages} ({filteredRecords.length} records)
            </span>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={currentPage === 1}
                className="px-3 py-1.5 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer min-h-[40px] flex items-center justify-center"
              >
                Previous
              </button>
              <button
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={currentPage === totalPages}
                className="px-3 py-1.5 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer min-h-[40px] flex items-center justify-center"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
