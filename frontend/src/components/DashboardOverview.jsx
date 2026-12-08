import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Calendar, 
  MapPin, 
  Box, 
  Users, 
  CalendarDays, 
  Clock, 
  ArrowRight, 
  CheckCircle2, 
  AlertTriangle,
  Plus,
  Pencil,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  UserCheck,
  Ticket,
  Truck,
  BarChart3,
  Bell,
  FileText,
  Download,
  Building,
  UserPlus,
  Ban,
  Wallet,
  TrendingUp,
  XCircle,
  ShieldCheck,
  Award
} from 'lucide-react';
import { todayISO, getLocalDateISO } from '../utils/date';
import { apiFetch, formatINR, errText } from '../utils/api';
import ContractBadge from './ContractBadge';


const API = `${API_BASE_URL}/api`;

export default function DashboardOverview({ 
  setActiveTab, 
  user, 
  onStartCheckIn, 
  onSelectTicket, 
  onRegisterEvent 
}) {
  const today = todayISO();
  const role = user?.role || 'Admin';
  const canManage = role === 'Admin' || role === 'Organizer';

  const [events, setEvents] = useState([]);
  const [venues, setVenues] = useState([]);
  const [resources, setResources] = useState([]);
  const [attendees, setAttendees] = useState([]);
  const [attStats, setAttStats] = useState({
    total_registered: 0,
    checked_in: 0,
    cancelled: 0,
    active_registrations: 0,
    absent: 0,
    attendance_rate: 0,
    per_event: []
  });
  const [vendorStats, setVendorStats] = useState({
    total: 0,
    active: 0
  });
  const [vendorData, setVendorData] = useState(null);
  const [vendorNotifications, setVendorNotifications] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Milestone 3: Financial & Reconciliation State (Admin & Organizer)
  const [overviewEventId, setOverviewEventId] = useState('all');
  const [financeSummary, setFinanceSummary] = useState(null);
  const [reconcileData, setReconcileData] = useState(null);
  const [pendingApprovals, setPendingApprovals] = useState([]);
  const [recentNotifications, setRecentNotifications] = useState([]);
  const [quickRejectModal, setQuickRejectModal] = useState(null);
  const [quickRejectReason, setQuickRejectReason] = useState('');
  const [overBudgetPrompt, setOverBudgetPrompt] = useState(null);
  const [dashboardSuccess, setDashboardSuccess] = useState('');

  // Dynamic Venue Availability State
  const [venueDate, setVenueDate] = useState(today);
  const [venueAvailabilityMap, setVenueAvailabilityMap] = useState({});
  const [todayAvailableCount, setTodayAvailableCount] = useState(0);

  // Mini Calendar State
  const [currentDate, setCurrentDate] = useState(new Date());

  // Fetch venue availability for dates
  useEffect(() => {
    if (role === 'Vendor') return;
    const fetchAvail = async () => {
      try {
        const res = await apiFetch(`${API}/venues/availability?date=${venueDate}`);
        if (res.ok) {
          const data = await res.json();
          const map = {};
          data.forEach((item) => {
            map[item.venue_id] = item;
          });
          setVenueAvailabilityMap(map);
          if (venueDate === today) {
            const freeCount = data.filter((item) => item.status === 'Free').length;
            setTodayAvailableCount(freeCount);
          }
        }
      } catch (err) {
        console.error('Failed to load venue availability for date:', err);
      }
    };
    fetchAvail();
  }, [venueDate, today, role]);

  useEffect(() => {
    if (role === 'Vendor') return;
    if (venueDate !== today) {
      apiFetch(`${API}/venues/availability?date=${today}`)
        .then((r) => (r.ok ? r.json() : []))
        .then((data) => {
          setTodayAvailableCount(data.filter((item) => item.status === 'Free').length);
        })
        .catch((err) => console.error(err));
    }
  }, [today, role]);

  // Main data loader
  const loadDashboardData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      if (role === 'Attendee') {
        const [evRes, atRes, vnRes] = await Promise.all([
          apiFetch(`${API}/events`),
          apiFetch(`${API}/attendees`),
          apiFetch(`${API}/venues`).catch(() => ({ ok: false }))
        ]);
        if (evRes.ok) setEvents(await evRes.json());
        if (atRes.ok) setAttendees(await atRes.json());
        if (vnRes.ok) setVenues(await vnRes.json());
      } else if (role === 'Vendor') {
        if (user?.vendor_id) {
          const [vRes, notifRes, evRes] = await Promise.all([
            apiFetch(`${API}/vendors/${user.vendor_id}`),
            apiFetch(`${API}/notifications?limit=5`).catch(() => ({ ok: false })),
            apiFetch(`${API}/events`).catch(() => ({ ok: false }))
          ]);
          if (vRes.ok) {
            const vd = await vRes.json();
            setVendorData(vd);
          }
          if (notifRes && notifRes.ok) {
            setVendorNotifications(await notifRes.json());
          }
          if (evRes && evRes.ok) {
            setEvents(await evRes.json());
          }
        }
      } else {
        // Admin & Organizer
        const financeUrl = overviewEventId !== 'all' ? `${API}/finance/summary?event_id=${overviewEventId}` : `${API}/finance/summary`;
        const pendUrl = `${API}/expenses?status=Pending${overviewEventId !== 'all' ? `&event_id=${overviewEventId}` : ''}`;

        const [ev, vn, rs, at, atts, vs, fin, rec, pend, notifs] = await Promise.all([
          apiFetch(`${API}/events`),
          apiFetch(`${API}/venues`),
          apiFetch(`${API}/resources`).catch(() => ({ ok: false })),
          apiFetch(`${API}/attendees`).catch(() => ({ ok: false })),
          apiFetch(`${API}/attendance/stats`).catch(() => ({ ok: false })),
          apiFetch(`${API}/vendors/stats`).catch(() => ({ ok: false })),
          apiFetch(financeUrl).catch(() => ({ ok: false })),
          apiFetch(`${API}/finance/reconcile`).catch(() => ({ ok: false })),
          apiFetch(pendUrl).catch(() => ({ ok: false })),
          apiFetch(`${API}/notifications/me?limit=5`).catch(() => ({ ok: false })),
        ]);

        if (ev.ok) setEvents(await ev.json());
        if (vn.ok) setVenues(await vn.json());
        if (rs && rs.ok) setResources(await rs.json());
        if (at && at.ok) setAttendees(await at.json());
        if (atts && atts.ok) setAttStats(await atts.json());
        if (vs && vs.ok) setVendorStats(await vs.json());
        if (fin && fin.ok) setFinanceSummary(await fin.json());
        if (rec && rec.ok) setReconcileData(await rec.json());
        if (pend && pend.ok) setPendingApprovals(await pend.json());
        if (notifs && notifs.ok) {
          const nd = await notifs.json();
          setRecentNotifications(nd.notifications || []);
        }
      }
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
      setError('Failed to load data. Check that the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  // Reload financial slices when overview event filter changes
  useEffect(() => {
    if (role === 'Admin' || role === 'Organizer') {
      const fetchFin = async () => {
        try {
          const url = overviewEventId !== 'all' ? `${API}/finance/summary?event_id=${overviewEventId}` : `${API}/finance/summary`;
          const pendUrl = `${API}/expenses?status=Pending${overviewEventId !== 'all' ? `&event_id=${overviewEventId}` : ''}`;
          const [fRes, pRes] = await Promise.all([
            apiFetch(url),
            apiFetch(pendUrl)
          ]);
          if (fRes.ok) setFinanceSummary(await fRes.json());
          if (pRes.ok) setPendingApprovals(await pRes.json());
        } catch (e) {
          console.error('Error reloading event finance summary:', e);
        }
      };
      fetchFin();
    }
  }, [overviewEventId]);

  const handleQuickApprove = async (id, allowOver = false) => {
    try {
      const url = `${API}/expenses/${id}/approve${allowOver ? '?allow_over_budget=true' : ''}`;
      const res = await apiFetch(url, { method: 'POST' });
      if (res.ok) {
        setDashboardSuccess('Expense approved successfully!');
        setOverBudgetPrompt(null);
        setTimeout(() => setDashboardSuccess(''), 3000);
        await loadDashboardData();
      } else {
        const data = await res.json().catch(() => ({}));
        const detail = errText(data.detail, 'Failed to approve expense.');
        if (role === 'Admin' && detail.includes('would exceed the event budget')) {
          setOverBudgetPrompt({ id, detail });
        } else {
          alert(detail);
        }
      }
    } catch (err) {
      alert('Error approving expense.');
    }
  };

  const handleConfirmQuickReject = async (e) => {
    e.preventDefault();
    if (!quickRejectReason.trim()) {
      alert('A reason is required to reject an expense.');
      return;
    }
    try {
      const res = await apiFetch(`${API}/expenses/${quickRejectModal.id}/reject`, {
        method: 'POST',
        body: JSON.stringify({ reason: quickRejectReason.trim() }),
      });
      if (res.ok) {
        setQuickRejectModal(null);
        setQuickRejectReason('');
        setDashboardSuccess('Expense rejected.');
        setTimeout(() => setDashboardSuccess(''), 3000);
        await loadDashboardData();
      } else {
        const data = await res.json().catch(() => ({}));
        alert(errText(data.detail, 'Failed to reject expense.'));
      }
    } catch (err) {
      alert('Error rejecting expense.');
    }
  };

  useEffect(() => {
    loadDashboardData();
  }, [user, role]);

  const handleCancelRegistration = async (id) => {
    if (!window.confirm('Are you sure you want to cancel this registration?')) return;
    try {
      const res = await apiFetch(`${API}/attendees/${id}/cancel`, { method: 'PUT' });
      if (res.ok) {
        await loadDashboardData();
      } else {
        const data = await res.json().catch(() => ({}));
        alert(data.detail || 'Failed to cancel registration');
      }
    } catch (err) {
      alert('Error cancelling registration');
    }
  };

  const getDisplayStatus = (evt) => {
    if (evt.status === 'Cancelled') return 'Cancelled';
    if (evt.date < today) return 'Completed';
    return evt.status || 'Scheduled';
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'Confirmed':
      case 'Scheduled':
        return 'bg-green-100 text-green-700';
      case 'In Progress':
        return 'bg-blue-100 text-blue-700';
      case 'Completed':
        return 'bg-slate-100 text-slate-700';
      case 'Cancelled':
        return 'bg-red-100 text-red-700';
      case 'Assigned':
        return 'bg-blue-100 text-blue-700';
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  // Calendar Helpers
  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();
  const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
  ];
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const firstDayIndex = new Date(year, month, 1).getDay();

  const prevMonth = () => setCurrentDate(new Date(year, month - 1, 1));
  const nextMonth = () => setCurrentDate(new Date(year, month + 1, 1));

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex items-center gap-3 text-slate-700 font-medium">
          <div className="w-5 h-5 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
          <span>Loading dashboard overview...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl flex items-center gap-3">
        <AlertTriangle size={20} className="shrink-0" />
        <span className="font-medium">{error}</span>
      </div>
    );
  }

  // =========================================================================
  // ATTENDEE ROLE DASHBOARD
  // =========================================================================
  if (role === 'Attendee') {
    const myRegistrations = attendees.filter((a) => a.status === 'Confirmed');
    const openEvents = events.filter((e) => e.status !== 'Cancelled');
    const myEventIds = new Set(myRegistrations.map((r) => r.event_id));

    return (
      <div className="space-y-8 max-w-6xl mx-auto">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Welcome back, {user?.name || user?.username}!
          </h1>
          <p className="text-slate-600 text-sm mt-1">
            Attendee Portal • View your registered events, access digital tickets, and browse open events.
          </p>
        </div>

        {/* Section 1: My Upcoming Events */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-600 flex items-center justify-center">
                <Ticket size={18} />
              </div>
              <div>
                <h2 className="text-lg font-bold text-[#0b1f3a]">My upcoming events</h2>
                <p className="text-xs text-slate-500">Your confirmed registrations and access passes</p>
              </div>
            </div>
            <span className="text-xs font-semibold px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-full">
              {myRegistrations.length} Registered
            </span>
          </div>

          <div className="p-6">
            {myRegistrations.length === 0 ? (
              <div className="text-center py-10 px-4 text-slate-600">
                <Ticket size={36} className="mx-auto mb-2 text-slate-400" />
                <p className="text-base font-medium text-slate-700">You haven't registered for any events yet.</p>
                <p className="text-sm text-slate-600 mt-1">Check out the events open for registration below to secure your spot!</p>
              </div>
            ) : (
              <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="My upcoming events table">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold">
                      <th className="py-3 px-4">Event Name</th>
                      <th className="py-3 px-4">Date & Time</th>
                      <th className="py-3 px-4">Venue</th>
                      <th className="py-3 px-4">Ticket ID</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4 text-center">Ticket Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {myRegistrations.map((reg) => (
                      <tr key={reg.id} className="hover:bg-slate-50 transition-colors">
                        <td className="py-3.5 px-4 font-semibold text-slate-900">
                          {reg.event_name}
                        </td>
                        <td className="py-3.5 px-4 text-slate-600 font-mono">
                          {reg.event_date || 'Upcoming'}
                        </td>
                        <td className="py-3.5 px-4 text-slate-600">
                          {reg.venue_name || 'Main Venue'}
                        </td>
                        <td className="py-3.5 px-4 font-mono font-bold text-blue-600">
                          {reg.ticket_id}
                        </td>
                        <td className="py-3.5 px-4">
                          <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-green-100 text-green-700">
                            {reg.status}
                          </span>
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <div className="inline-flex items-center gap-2">
                            <button
                              onClick={() => onSelectTicket ? onSelectTicket(reg.ticket_id) : setActiveTab('tickets')}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs rounded-lg shadow-2xs transition-colors"
                            >
                              <Download size={14} />
                              <span>Download Ticket</span>
                            </button>
                            <button
                              onClick={() => handleCancelRegistration(reg.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 bg-amber-50 hover:bg-amber-100 text-amber-700 font-medium text-xs rounded-lg transition-colors border border-amber-200"
                              title="Cancel Registration"
                            >
                              <Ban size={13} />
                              <span>Cancel</span>
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Section 2: Events Open for Registration */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-green-100 text-green-600 flex items-center justify-center">
                <CalendarDays size={18} />
              </div>
              <div>
                <h2 className="text-lg font-bold text-[#0b1f3a]">Events open for registration</h2>
                <p className="text-xs text-slate-500">Upcoming conferences, seminars, and workshops</p>
              </div>
            </div>
            <button
              onClick={() => setActiveTab('events')}
              className="text-xs font-semibold text-blue-600 hover:text-blue-700 flex items-center gap-1"
            >
              <span>View All Events</span>
              <ArrowRight size={14} />
            </button>
          </div>

          <div className="p-6">
            {openEvents.length === 0 ? (
              <p className="text-center py-8 text-slate-400">No events currently open for registration.</p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {openEvents.map((evt) => {
                  const isRegistered = myEventIds.has(evt.id);
                  return (
                    <div
                      key={evt.id}
                      className="p-5 rounded-xl border border-slate-200 hover:border-blue-300 hover:shadow-sm transition-all bg-white flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2 mb-2">
                          <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-600 border border-blue-100">
                            {evt.type || 'Event'}
                          </span>
                          {isRegistered && (
                            <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-green-100 text-green-700">
                              Registered
                            </span>
                          )}
                        </div>
                        <h3 className="font-bold text-base text-slate-900 mb-1 line-clamp-1">
                          {evt.name}
                        </h3>
                        <p className="text-xs text-slate-500 mb-3 line-clamp-2">
                          {evt.description || 'Join us for this exciting event experience.'}
                        </p>
                        <div className="space-y-1 text-xs text-slate-600 mb-4">
                          <div className="flex items-center gap-1.5">
                            <Calendar size={13} className="text-slate-400" />
                            <span>{evt.date}</span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <Clock size={13} className="text-slate-400" />
                            <span>{evt.start_time || '09:00'} - {evt.end_time || '17:00'}</span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <MapPin size={13} className="text-slate-400" />
                            <span className="truncate">{evt.venue?.name || 'Main Auditorium'}</span>
                          </div>
                        </div>
                      </div>

                      <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
                        <span className="text-xs text-slate-600">
                          Capacity: {evt.expected_attendees || 100}
                        </span>
                        {isRegistered ? (
                          <span className="text-xs font-semibold text-green-700 flex items-center gap-1">
                            <CheckCircle2 size={14} /> Registered
                          </span>
                        ) : (
                          <button
                            onClick={() => onRegisterEvent ? onRegisterEvent(evt.id) : setActiveTab('registration')}
                            className="px-3.5 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs rounded-lg transition-colors shadow-2xs"
                          >
                            Register
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // =========================================================================
  // VENDOR ROLE DASHBOARD
  // =========================================================================
  if (role === 'Vendor') {
    const assignments = vendorData?.assignments || [];

    return (
      <div className="space-y-8 max-w-6xl mx-auto">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Welcome, {vendorData?.company_name || user?.name || user?.username}!
          </h1>
          <p className="text-slate-600 text-sm mt-1">
            Service Partner Portal • Review your event assignments, contractual agreement, and notifications.
          </p>
        </div>

        {/* Contract Status & Expiry Badge Card */}
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center font-bold">
              <FileText size={24} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="font-bold text-lg text-slate-800">
                  Contract Agreement
                </h2>
                <span className="font-mono text-xs font-semibold text-slate-500">
                  ({vendorData?.contract_id || 'CON-2026-N/A'})
                </span>
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                Valid from <span className="font-medium text-slate-700">{vendorData?.contract_start || 'N/A'}</span> to{' '}
                <span className="font-medium text-slate-700">{vendorData?.contract_end || 'N/A'}</span> • {vendorData?.payment_terms || 'Net 30'}
              </p>
            </div>
          </div>

          <div>
            <ContractBadge vendor={vendorData} />
          </div>
        </div>

        {/* 2-Column: Assigned Events & Notifications */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Column: My Assigned Events */}
          <div className="lg:col-span-8 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <div className="flex items-center gap-2">
                <CalendarDays size={18} className="text-blue-600" />
                <h2 className="font-bold text-base text-slate-800">My Assigned Events</h2>
              </div>
              <span className="text-xs font-semibold px-2 py-0.5 bg-slate-100 text-slate-600 rounded-full">
                {assignments.length} Total
              </span>
            </div>

            <div className="p-6">
              {assignments.length === 0 ? (
                <div className="text-center py-12 text-slate-600 text-sm">
                  No events currently assigned.
                </div>
              ) : (
                <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="My assigned events table">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold">
                        <th className="py-2.5 px-3">Date</th>
                        <th className="py-2.5 px-3">Time</th>
                        <th className="py-2.5 px-3">Event Name</th>
                        <th className="py-2.5 px-3">Venue</th>
                        <th className="py-2.5 px-3">Service Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {assignments.map((a) => (
                        <tr key={a.id} className="hover:bg-slate-50">
                          <td className="py-3 px-3 font-mono text-slate-700">{a.date || 'TBD'}</td>
                          <td className="py-3 px-3 text-slate-500 font-mono text-xs">{a.time || 'All Day'}</td>
                          <td className="py-3 px-3 font-semibold text-slate-900">{a.event_name}</td>
                          <td className="py-3 px-3 text-slate-600">{a.venue || 'Unassigned'}</td>
                          <td className="py-3 px-3">
                            <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusBadge(a.service_status)}`}>
                              {a.service_status || 'Assigned'}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          {/* Right Column: Latest Notifications */}
          <div className="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Bell size={18} className="text-blue-600" />
                <h2 className="font-bold text-base text-slate-800">Latest Notifications</h2>
              </div>
              <span className="text-xs font-semibold px-2 py-0.5 bg-blue-50 text-blue-700 rounded-full">
                {vendorNotifications.length}
              </span>
            </div>

            <div className="space-y-3">
              {vendorNotifications.length === 0 ? (
                <div className="py-8 text-center text-slate-600 text-xs">
                  No new notifications.
                </div>
              ) : (
                vendorNotifications.map((notif) => (
                  <div
                    key={notif.id}
                    className="p-3 rounded-lg border border-slate-100 bg-slate-50/60 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-semibold text-slate-800">
                      <span>{notif.type || 'Notice'}</span>
                      <span className="text-[10px] text-slate-400 font-mono">
                        {notif.created_at?.slice(0, 10)}
                      </span>
                    </div>
                    <p className="text-slate-600 leading-relaxed">{notif.message}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // =========================================================================
  // ORGANIZER & ADMIN DASHBOARD
  // =========================================================================
  const upcoming = events.filter((e) => e.date >= today && e.status !== 'Cancelled');
  const totalEvents = events.length;
  const availableVenues = venues.filter((v) => v.availability !== 'Maintenance').length;
  const activeRegistrations = attStats.active_registrations || 
    (attStats.total_registered - (attStats.cancelled || 0));
  const checkedInCount = attStats.checked_in || 0;
  const attendanceRate = attStats.attendance_rate || 0;

  return (
    <div className="space-y-8">
      {/* Top Banner, Filter, Consistency Badge & Quick Actions */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-800">
              {role === 'Organizer' ? 'Event Operations & Financial Dashboard' : 'System Administration & Financial Overview'}
            </h1>
            {reconcileData?.consistent && (
              <span className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full text-xs font-semibold shadow-2xs">
                <ShieldCheck size={14} className="text-emerald-600" />
                <span>Financial data consistent ({reconcileData.consistency_percent || 100}%)</span>
              </span>
            )}
          </div>
          <p className="text-slate-600 text-sm mt-1">
            Real-time monitoring of budgets, line-item approvals, registrations, and venue schedules.
          </p>
        </div>

        {/* Filter and Quick Actions */}
        <div className="flex items-center flex-wrap gap-2.5">
          {/* Event Filter */}
          <div className="flex items-center gap-2 bg-white px-3 py-1.5 rounded-lg border border-slate-200 shadow-2xs">
            <span className="text-xs font-semibold text-slate-500">Filter Event:</span>
            <select
              aria-label="Filter overview by event"
              value={overviewEventId}
              onChange={(e) => setOverviewEventId(e.target.value)}
              className="text-xs font-bold text-slate-800 bg-transparent focus:outline-none cursor-pointer"
            >
              <option value="all">All Events</option>
              {events.map((evt) => (
                <option key={evt.id} value={evt.id}>{evt.name}</option>
              ))}
            </select>
          </div>

          <button
            onClick={() => setActiveTab('events')}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs rounded-lg shadow-sm transition-all"
          >
            <Plus size={15} />
            <span>Create Event</span>
          </button>
          <button
            onClick={() => setActiveTab('registration')}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-emerald-800 hover:bg-emerald-900 text-white font-medium text-xs rounded-lg shadow-sm transition-all"
          >
            <UserPlus size={15} />
            <span>Register Attendee</span>
          </button>
          <button
            onClick={() => setActiveTab('attendance')}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-purple-700 hover:bg-purple-800 text-white font-medium text-xs rounded-lg shadow-sm transition-all"
          >
            <UserCheck size={15} />
            <span>Start Check-in</span>
          </button>
        </div>
      </div>

      {/* Success Notification */}
      {dashboardSuccess && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium rounded-lg flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={18} className="text-emerald-600" />
            <span>{dashboardSuccess}</span>
          </div>
          <button onClick={() => setDashboardSuccess('')} className="text-emerald-700 font-bold text-xs">✕</button>
        </div>
      )}

      {/* Over-budget Prompt for Admin */}
      {overBudgetPrompt && (
        <div className="p-4 bg-amber-50 border border-amber-300 rounded-lg text-amber-900 text-sm shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle size={20} className="text-amber-600 shrink-0" />
            <div>
              <p className="font-semibold">{overBudgetPrompt.detail}</p>
              <p className="text-xs text-amber-700">As Administrator, you may override the budget constraint.</p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => handleQuickApprove(overBudgetPrompt.id, true)}
              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-medium text-xs rounded-lg shadow-2xs"
            >
              Approve Anyway
            </button>
            <button
              onClick={() => setOverBudgetPrompt(null)}
              className="px-2.5 py-1.5 bg-white border border-amber-300 text-amber-800 text-xs font-medium rounded-lg hover:bg-amber-100"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* 8 Metric Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: Total Events */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Total Events</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Calendar size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {financeSummary?.total_events ?? totalEvents}
          </div>
          <div className="text-xs text-slate-600 mt-1">{upcoming.length} upcoming scheduled</div>
        </div>

        {/* Card 2: Registered Attendees */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Registered Attendees</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <Users size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {financeSummary?.registered_attendees ?? activeRegistrations}
          </div>
          <div className="text-xs text-slate-600 mt-1">{checkedInCount} checked in ({attendanceRate}%)</div>
        </div>

        {/* Card 3: Total Event Budget */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Total Event Budget</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Wallet size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(financeSummary?.total_budget)}
          </div>
          <div className="text-xs text-slate-600 mt-1">Approved budget allocation</div>
        </div>

        {/* Card 4: Actual Expenses (Approved) */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Actual Expenses (Approved)</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <CheckCircle2 size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-emerald-600">
            {formatINR(financeSummary?.approved_expenses)}
          </div>
          <div className="text-xs text-slate-600 mt-1">{financeSummary?.approved_count ?? 0} approved line items</div>
        </div>

        {/* Card 5: Remaining Budget */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Remaining Budget</span>
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <TrendingUp size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(financeSummary?.remaining_budget)}
          </div>
          <div className="text-xs text-slate-600 mt-1">Available uncommitted funds</div>
        </div>

        {/* Card 6: Sponsorship Revenue */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Sponsorship Revenue</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Award size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(financeSummary?.sponsorship_total)}
          </div>
          <div className="text-xs text-slate-600 mt-1">
            Received: {formatINR(financeSummary?.sponsorship_received)}
          </div>
        </div>

        {/* Card 7: Pending Expenses */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Pending Expenses</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-amber-600">
            {formatINR(financeSummary?.pending_expenses)}
          </div>
          <div className="text-xs text-slate-600 mt-1">{financeSummary?.pending_count ?? 0} requests awaiting review</div>
        </div>

        {/* Card 8: Approved Expenses Count & Breakdown */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Approved Expenses</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <CheckCircle2 size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {financeSummary?.approved_count ?? 0} Items
          </div>
          <div className="text-xs text-slate-600 mt-1">
            Total {formatINR(financeSummary?.approved_expenses)}
          </div>
        </div>
      </div>

      {/* Budget Utilization Progress Bar Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <TrendingUp size={18} className="text-blue-600" />
            <h2 className="font-bold text-sm text-slate-800">Overall Budget Utilization</h2>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-bold font-mono text-slate-900">
              {financeSummary?.utilization_percent != null ? `${financeSummary.utilization_percent}%` : '0%'}
            </span>
            <span
              className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                (financeSummary?.utilization_percent || 0) > 100
                  ? 'bg-red-100 text-red-700'
                  : (financeSummary?.utilization_percent || 0) >= 75
                  ? 'bg-amber-100 text-amber-700'
                  : 'bg-emerald-100 text-emerald-700'
              }`}
            >
              {(financeSummary?.utilization_percent || 0) > 100
                ? 'Over Budget'
                : (financeSummary?.utilization_percent || 0) >= 75
                ? 'High Utilization (75-100%)'
                : 'Optimal (<75%)'}
            </span>
          </div>
        </div>

        <div className="w-full bg-slate-100 rounded-full h-3 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              (financeSummary?.utilization_percent || 0) > 100
                ? 'bg-red-500'
                : (financeSummary?.utilization_percent || 0) >= 75
                ? 'bg-amber-500'
                : 'bg-emerald-500'
            }`}
            style={{ width: `${Math.min(financeSummary?.utilization_percent || 0, 100)}%` }}
          />
        </div>

        <div className="flex items-center justify-between text-xs text-slate-600 pt-1">
          <span>Target operational limit: &lt; 75%</span>
          <span>Approved: {formatINR(financeSummary?.approved_expenses)} of {formatINR(financeSummary?.total_budget)}</span>
        </div>
      </div>

      {/* Upcoming Events List with Budget and Pending Approvals */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-600 flex items-center justify-center">
              <CalendarDays size={18} />
            </div>
            <div>
              <h2 className="text-lg font-bold text-[#0b1f3a]">Upcoming Events & Operations</h2>
              <p className="text-xs text-slate-500">Upcoming schedule, budget metrics, pending requests, and attendance</p>
            </div>
          </div>
          <button
            onClick={() => setActiveTab('events')}
            className="text-xs font-semibold text-blue-600 hover:text-blue-700 flex items-center gap-1"
          >
            <span>View All</span>
            <ArrowRight size={14} />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-xs">
                <th className="py-3 px-4">Event Name</th>
                <th className="py-3 px-4">Date & Time</th>
                <th className="py-3 px-4">Venue</th>
                <th className="py-3 px-4 text-right">Budget</th>
                <th className="py-3 px-4 text-center">Pending Approvals</th>
                <th className="py-3 px-4 text-center">Registered</th>
                <th className="py-3 px-4 text-center">Checked In</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-center">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {upcoming.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-slate-400 text-sm">
                    No upcoming events scheduled.
                  </td>
                </tr>
              ) : (
                upcoming.map((e) => {
                  const evStat = attStats.per_event?.find((p) => p.event_id === e.id);
                  const registeredCount = evStat ? (evStat.active_registrations ?? evStat.registrations) : (attendees.filter((a) => a.event_id === e.id && a.status === 'Confirmed').length || 0);
                  const checkedCount = evStat ? evStat.checked_in : (attendees.filter((a) => a.event_id === e.id && a.is_checked_in).length || 0);
                  const evtPendingCount = pendingApprovals.filter((p) => p.event_id === e.id).length;

                  return (
                    <tr key={e.id} className="hover:bg-slate-50 transition-colors">
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-900 text-sm">{e.name}</div>
                        <span className="text-xs text-slate-500">{e.type || 'Event'}</span>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-slate-600">
                        <div>{e.date}</div>
                        <div className="text-slate-400">{e.start_time || '09:00'} - {e.end_time || '17:00'}</div>
                      </td>
                      <td className="py-3.5 px-4 text-slate-600 text-sm">
                        {e.venue ? e.venue.name : <span className="text-slate-400 italic">Unassigned</span>}
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                        {formatINR(e.budget)}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        {evtPendingCount > 0 ? (
                          <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-100 text-amber-800">
                            {evtPendingCount} Pending
                          </span>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-center font-bold text-slate-700">
                        {registeredCount}
                      </td>
                      <td className="py-3.5 px-4 text-center font-bold text-emerald-600">
                        {checkedCount}
                      </td>
                      <td className="py-3.5 px-4">
                        <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${getStatusBadge(getDisplayStatus(e))}`}>
                          {getDisplayStatus(e)}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <button
                          onClick={() => onStartCheckIn ? onStartCheckIn(e.id) : setActiveTab('attendance')}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs rounded-lg transition-colors shadow-2xs"
                          title="Open Attendance Check-in for this event"
                        >
                          <UserCheck size={14} />
                          <span>Start Check-in</span>
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 2-Column: Pending Approvals Quick List & Recent Notifications */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left (7 cols): Pending Approvals Quick List */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Clock size={18} className="text-amber-500" />
              <h2 className="font-bold text-base text-slate-800">Pending Approvals Quick Action</h2>
            </div>
            <button
              onClick={() => setActiveTab('budget')}
              className="text-xs font-semibold text-blue-600 hover:text-blue-700 flex items-center gap-1"
            >
              <span>Manage in Budget</span>
              <ArrowRight size={13} />
            </button>
          </div>

          <div tabIndex={0} role="region" aria-label="Pending approvals list" className="space-y-3 max-h-[300px] overflow-y-auto pr-1">
            {pendingApprovals.length === 0 ? (
              <div className="py-10 text-center text-slate-600 text-xs">
                No pending requests requiring approval.
              </div>
            ) : (
              pendingApprovals.map((req) => (
                <div
                  key={req.id}
                  className="p-3.5 rounded-xl border border-amber-100 bg-amber-50/40 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-slate-800">{req.category}</span>
                      <span className="font-mono font-bold text-slate-900">• {formatINR(req.amount)}</span>
                      <span className="text-[11px] text-slate-500">({req.event_name})</span>
                    </div>
                    <p className="text-slate-600 truncate max-w-md">{req.description}</p>
                    <div className="text-[11px] text-slate-600">
                      By: {req.vendor_name || req.requested_by_name || 'Vendor'} • {req.expense_date}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      onClick={() => handleQuickApprove(req.id)}
                      className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white font-medium rounded-md text-[11px] flex items-center gap-1 shadow-2xs"
                    >
                      <CheckCircle2 size={13} />
                      <span>Approve</span>
                    </button>
                    <button
                      onClick={() => {
                        setQuickRejectModal(req);
                        setQuickRejectReason('');
                      }}
                      className="px-2.5 py-1 bg-red-600 hover:bg-red-700 text-white font-medium rounded-md text-[11px] flex items-center gap-1 shadow-2xs"
                    >
                      <XCircle size={13} />
                      <span>Reject</span>
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right (5 cols): Recent Notifications */}
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Bell size={18} className="text-blue-600" />
              <h2 className="font-bold text-base text-slate-800">Recent Notifications</h2>
            </div>
            <button
              onClick={() => setActiveTab('notifications')}
              className="text-xs font-semibold text-blue-600 hover:text-blue-700 flex items-center gap-1"
            >
              <span>View All</span>
              <ArrowRight size={13} />
            </button>
          </div>

          <div tabIndex={0} role="region" aria-label="Recent notifications list" className="space-y-3 max-h-[300px] overflow-y-auto">
            {recentNotifications.length === 0 ? (
              <div className="py-10 text-center text-slate-600 text-xs">
                No recent notifications.
              </div>
            ) : (
              recentNotifications.map((n) => (
                <div key={n.id} className="p-3 rounded-lg border border-slate-100 bg-slate-50/50 text-xs space-y-1">
                  <div className="flex items-center justify-between font-semibold text-slate-800">
                    <span className="truncate max-w-[200px]">{n.title || n.type}</span>
                    <span className="text-[10px] text-slate-400 font-mono">
                      {n.created_at ? n.created_at.slice(0, 16) : ''}
                    </span>
                  </div>
                  <p className="text-slate-600 text-[11px] line-clamp-2 leading-relaxed">{n.message}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Quick Reject Modal */}
      {quickRejectModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-lg text-red-600 flex items-center gap-2">
                <XCircle size={20} />
                <span>Reject Expense Request</span>
              </h3>
              <button onClick={() => setQuickRejectModal(null)} className="text-slate-400 hover:text-slate-600 font-bold">✕</button>
            </div>
            <form onSubmit={handleConfirmQuickReject} className="space-y-4 text-sm">
              <p className="text-xs text-slate-600">
                Please enter a reason for rejecting the request for{' '}
                <strong className="text-slate-800">{formatINR(quickRejectModal.amount)}</strong> ({quickRejectModal.description}):
              </p>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Rejection Reason (Required) *
                </label>
                <textarea
                  rows={3}
                  required
                  value={quickRejectReason}
                  onChange={(e) => setQuickRejectReason(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-red-500 focus:outline-none"
                  placeholder="e.g. Budget cap reached for this category"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setQuickRejectModal(null)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 text-xs font-medium rounded-lg hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!quickRejectReason.trim()}
                  className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-xs font-medium rounded-lg shadow-sm disabled:opacity-50"
                >
                  Confirm Rejection
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bottom Grid: Venue Availability Widget & Mini Calendar */}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (8 cols): Venue Availability */}
        <div className="lg:col-span-8 bg-white rounded-xl border border-slate-200 shadow-sm p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-100 gap-3 mb-4">
            <div>
              <h2 className="font-bold text-lg text-slate-800">Venue Schedule & Availability</h2>
              <p className="text-xs text-slate-500">Real-time status check by date</p>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-500">Date:</span>
              <input
                aria-label="Filter venues by date"
                type="date"
                value={venueDate}
                onChange={(e) => setVenueDate(e.target.value)}
                className="px-3 py-1.5 border border-slate-300 rounded-lg text-xs font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {venues.map((v) => {
              const avail = venueAvailabilityMap[v.id];
              const isFree = avail ? avail.status === 'Free' : true;
              const isMaint = v.availability === 'Maintenance' || (avail && avail.status === 'Maintenance');

              return (
                <div
                  key={v.id}
                  className="p-4 rounded-xl border border-slate-100 bg-slate-50/50 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-sm text-slate-800 truncate">{v.name}</h3>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        isMaint
                          ? 'bg-slate-200 text-slate-700'
                          : isFree
                          ? 'bg-green-100 text-green-700'
                          : 'bg-red-100 text-red-700'
                      }`}
                    >
                      {isMaint ? 'Maintenance' : isFree ? 'Free' : 'Booked'}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 flex items-center gap-1">
                    <Users size={12} />
                    <span>Capacity: {v.capacity}</span>
                  </div>
                  {!isFree && avail?.event_name && (
                    <div className="text-[11px] text-red-600 font-medium truncate pt-1 border-t border-slate-200">
                      {avail.event_name}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Right Column (4 cols): Mini Calendar */}
        <div className="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <h2 className="font-bold text-base text-slate-800">
              {monthNames[month]} {year}
            </h2>
            <div className="flex items-center gap-1">
              <button onClick={prevMonth} aria-label="Previous month" className="p-1 hover:bg-slate-100 rounded text-slate-500">
                <ChevronLeft size={16} />
              </button>
              <button onClick={nextMonth} aria-label="Next month" className="p-1 hover:bg-slate-100 rounded text-slate-500">
                <ChevronRight size={16} />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-7 gap-1 text-center text-xs">
            {['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'].map((d) => (
              <span key={d} className="font-bold text-slate-400 py-1">{d}</span>
            ))}
            {Array.from({ length: firstDayIndex }).map((_, i) => (
              <span key={`empty-${i}`} />
            ))}
            {Array.from({ length: daysInMonth }).map((_, i) => {
              const d = i + 1;
              const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
              const isToday = dateStr === today;
              const hasEvent = events.some((e) => e.date === dateStr && e.status !== 'Cancelled');

              return (
                <button
                  key={d}
                  onClick={() => setVenueDate(dateStr)}
                  className={`py-1.5 rounded-md font-medium text-xs transition-colors ${
                    isToday
                      ? 'bg-blue-600 text-white font-bold'
                      : venueDate === dateStr
                      ? 'bg-blue-100 text-blue-700'
                      : hasEvent
                      ? 'bg-blue-50 text-blue-600 font-semibold'
                      : 'text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {d}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
