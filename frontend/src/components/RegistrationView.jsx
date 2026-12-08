import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  UserPlus, 
  Search, 
  Ticket, 
  Ban, 
  Trash2, 
  CheckCircle, 
  AlertCircle, 
  Calendar, 
  MapPin, 
  Users, 
  Tag, 
  Info,
  Check
} from 'lucide-react';
import { todayISO, getLocalDateISO } from '../utils/date';
import { apiFetch, errText } from '../utils/api';

const API_ATTENDEES = `${API_BASE_URL}/api/attendees`;
const API_EVENTS = `${API_BASE_URL}/api/events`;

const CATEGORIES = [
  { name: 'General', color: 'bg-blue-100 text-blue-700 border-blue-200' },
  { name: 'VIP', color: 'bg-purple-100 text-purple-700 border-purple-200' },
  { name: 'Speaker', color: 'bg-amber-100 text-amber-700 border-amber-200' },
  { name: 'Sponsor', color: 'bg-emerald-100 text-emerald-700 border-emerald-200' },
  { name: 'Volunteer', color: 'bg-cyan-100 text-cyan-700 border-cyan-200' },
  { name: 'Guest', color: 'bg-slate-100 text-slate-700 border-slate-200' }
];

export default function RegistrationView({ user, onViewTicket, setActiveTab, initialEventId = null }) {
  const [attendees, setAttendees] = useState([]);
  const [events, setEvents] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 50;
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // Registration Form State
  useEffect(() => {
    if (initialEventId) {
      setFormData(prev => ({ ...prev, event_id: String(initialEventId) }));
      fetchEventSummary(initialEventId);
    }
  }, [initialEventId]);

  const [formData, setFormData] = useState({
    full_name: user?.role === 'Attendee' ? user.name || '' : '',
    email: user?.role === 'Attendee' ? user.email || '' : '',
    phone: '',
    category: 'General',
    event_id: ''
  });

  const [touched, setTouched] = useState({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState(null);
  const [successInfo, setSuccessInfo] = useState(null);
  const [eventSummary, setEventSummary] = useState(null);

  const todayStr = todayISO();

  const fetchEventSummary = async (eventId) => {
    if (!eventId) {
      setEventSummary(null);
      return;
    }
    try {
      if (user?.role === 'Attendee') return;
    const res = await apiFetch(`${API_BASE_URL}/api/events/${eventId}/summary`).catch(() => ({ ok: false }));
      if (res.ok) {
        setEventSummary(await res.json());
      } else {
        setEventSummary(null);
      }
    } catch (err) {
      console.error('Failed to load event summary:', err);
      setEventSummary(null);
    }
  };

  useEffect(() => {
    fetchEventSummary(formData.event_id);
  }, [formData.event_id]);

  const fetchData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [attRes, evRes] = await Promise.all([
        apiFetch(API_ATTENDEES),
        apiFetch(API_EVENTS)
      ]);
      if (!attRes.ok || !evRes.ok) throw new Error('Failed to load data');
      const attData = await attRes.json();
      const evData = await evRes.json();
      setAttendees(attData);
      setEvents(evData);

      // Pre-select first upcoming event if none selected
      const upcoming = evData.filter(e => e.date >= todayStr && e.status !== 'Cancelled' && e.status !== 'Completed');
      if (upcoming.length > 0 && !formData.event_id) {
        setFormData(prev => ({ ...prev, event_id: String(upcoming[0].id) }));
      }
    } catch (err) {
      setError('Could not connect to backend. Please ensure server is running.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Validation rules
  const validateFullName = (name) => {
    if (!name || name.trim().length < 2) return 'Full name is required.';
    return '';
  };

  const validateEmail = (email) => {
    if (!email || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return 'Enter a valid email address.';
    return '';
  };

  const validatePhone = (phone) => {
    if (!phone) return 'Enter a valid 10-digit phone number.';
    const clean = phone.replace(/[\s\-]/g, '').replace(/^(\+91|91)/, '');
    if (clean.length !== 10 || !/^\d+$/.test(clean)) return 'Enter a valid 10-digit phone number.';
    return '';
  };

  const fullNameError = touched.full_name ? validateFullName(formData.full_name) : '';
  const emailError = touched.email ? validateEmail(formData.email) : '';
  const phoneError = touched.phone ? validatePhone(formData.phone) : '';

  const isFormValid = 
    !validateFullName(formData.full_name) &&
    !validateEmail(formData.email) &&
    !validatePhone(formData.phone) &&
    formData.event_id;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setTouched({ full_name: true, email: true, phone: true, event_id: true });
    setFormError(null);
    setSuccessInfo(null);

    const fnErr = validateFullName(formData.full_name);
    const emErr = validateEmail(formData.email);
    const phErr = validatePhone(formData.phone);

    if (fnErr || emErr || phErr || !formData.event_id) {
      setFormError(fnErr || emErr || phErr || 'Please select an event.');
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await apiFetch(API_ATTENDEES, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: formData.full_name.trim(),
          email: user?.role === 'Attendee' ? (user.email || formData.email).trim() : formData.email.trim(),
          phone: formData.phone.trim(),
          category: formData.category,
          event_id: parseInt(formData.event_id, 10)
        })
      });
      const data = await res.json();
      if (!res.ok) {
        setFormError(errText(data.detail, 'Registration failed.'));
        return;
      }

      setSuccessInfo(data);
      // Reset form if admin/organizer
      if (user?.role !== 'Attendee') {
        setFormData(prev => ({ ...prev, full_name: '', email: '', phone: '' }));
        setTouched({});
      }
      fetchData();
      if (formData.event_id) fetchEventSummary(formData.event_id);
    } catch (err) {
      setFormError('Failed to connect to backend.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCancelRegistration = async (id) => {
    if (!window.confirm('Are you sure you want to cancel this registration?')) return;
    try {
      const res = await apiFetch(`${API_ATTENDEES}/${id}/cancel`, { method: 'PUT' });
      const data = await res.json();
      if (!res.ok) {
        alert(errText(data.detail, 'Failed to cancel registration'));
        return;
      }
      fetchData();
      if (formData.event_id) fetchEventSummary(formData.event_id);
    } catch (err) {
      alert('Network error while cancelling registration.');
    }
  };

  const handleDeleteAttendee = async (id) => {
    if (!window.confirm('Are you sure you want to delete this attendee record? This cannot be undone.')) return;
    try {
      const res = await apiFetch(`${API_ATTENDEES}/${id}`, { method: 'DELETE' });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        alert(errText(data.detail, 'Failed to delete attendee'));
        return;
      }
      fetchData();
      if (formData.event_id) fetchEventSummary(formData.event_id);
    } catch (err) {
      alert('Network error while deleting attendee.');
    }
  };

  const selectedEvent = events.find(e => String(e.id) === String(formData.event_id));
  const upcomingEvents = events.filter(e => e.date >= todayStr && e.status !== 'Cancelled' && e.status !== 'Completed');

  const totalCapacity = eventSummary?.capacity || (selectedEvent?.venue ? selectedEvent.venue.capacity : (selectedEvent?.expected_attendees || 0));
  const registeredCount = eventSummary?.registrations ?? eventSummary?.registrations_count ?? 0;
  const seatsLeft = eventSummary?.seats_left !== undefined ? eventSummary.seats_left : Math.max(0, totalCapacity - registeredCount);
  const isEventFull = eventSummary ? eventSummary.seats_left === 0 : (totalCapacity > 0 && registeredCount >= totalCapacity);

  // Filter list
  const filteredAttendees = attendees.filter(a => {
    // If attendee role, only view their own records
    if (user?.role === 'Attendee' && user?.email) {
      if (a.email.toLowerCase() !== user.email.toLowerCase()) return false;
    }
    const q = searchTerm.toLowerCase();
    const regId = `reg${String(a.id).padStart(3, '0')}`;
    return (
      (a.full_name && a.full_name.toLowerCase().includes(q)) ||
      (a.email && a.email.toLowerCase().includes(q)) ||
      (a.ticket_id && a.ticket_id.toLowerCase().includes(q)) ||
      (a.event_name && a.event_name.toLowerCase().includes(q)) ||
      regId.includes(q)
    );
  });

  const totalPages = Math.ceil(filteredAttendees.length / pageSize) || 1;
  const pagedAttendees = filteredAttendees.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Page Title */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Attendee Registration</h1>
        <p className="text-base text-slate-600 mt-1">Register participants, assign tickets, and manage event attendance passes.</p>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-xl flex items-center gap-2">
          <AlertCircle size={18} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Success Notification Panel */}
      {successInfo && (
        <div className="p-6 bg-green-50 border border-green-200 rounded-xl shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <CheckCircle size={24} className="text-green-600 shrink-0 mt-0.5" />
            <div>
              <h3 className="text-lg font-bold text-green-900">Registration Successful!</h3>
              <p className="text-base text-green-800 mt-0.5">
                Ticket <strong className="font-mono text-green-900 font-bold">{successInfo.ticket_id}</strong> issued for <strong>{successInfo.full_name}</strong>.
              </p>
              <div className="text-sm text-green-700 mt-1">
                Event: {successInfo.event_name} • Venue: {successInfo.event_venue}
              </div>
            </div>
          </div>
          <button
            onClick={() => {
              if (onViewTicket) onViewTicket(successInfo);
              else if (setActiveTab) setActiveTab('tickets');
            }}
            className="px-5 py-2.5 bg-green-600 hover:bg-green-700 text-white rounded-lg font-semibold text-base shadow-sm transition-colors shrink-0 flex items-center gap-2"
          >
            <Ticket size={18} />
            <span>View Ticket</span>
          </button>
        </div>
      )}

      {/* 2-Column Registration Form */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Card: Form */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 shadow-sm p-6">
          <div className="flex items-center gap-2 pb-4 mb-5 border-b border-slate-100">
            <UserPlus size={20} className="text-blue-600" />
            <h2 className="text-xl font-bold text-[#0b1f3a]">Register Attendee</h2>
          </div>

          {formError && (
            <div className="mb-5 p-3.5 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-lg flex items-center gap-2">
              <AlertCircle size={18} className="shrink-0" />
              <span>{formError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Full Name */}
            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Full Name <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <input
                  type="text"
                  value={formData.full_name}
                  onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
                  onBlur={() => setTouched({ ...touched, full_name: true })}
                  placeholder="e.g. Priya Sharma"
                  className={`w-full px-4 py-2.5 text-base rounded-lg border transition-colors ${
                    fullNameError 
                      ? 'border-red-300 focus:border-red-500 focus:ring-1 focus:ring-red-500 bg-red-50/20' 
                      : touched.full_name && !validateFullName(formData.full_name)
                      ? 'border-green-300 focus:border-green-500 focus:ring-1 focus:ring-green-500 bg-green-50/10'
                      : 'border-slate-200 focus:border-blue-500 focus:ring-1 focus:ring-blue-500'
                  }`}
                />
                {touched.full_name && !validateFullName(formData.full_name) && (
                  <CheckCircle size={18} className="absolute right-3.5 top-3 text-green-600" />
                )}
              </div>
              {fullNameError && (
                <p className="text-sm text-red-600 mt-1 flex items-center gap-1 font-medium">
                  <AlertCircle size={14} />
                  <span>{fullNameError}</span>
                </p>
              )}
            </div>

            {/* Email & Phone Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-base font-semibold text-slate-700 mb-1.5">
                  Email Address <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <input
                    type="email"
                    value={user?.role === 'Attendee' ? (user.email || formData.email) : formData.email}
                    readOnly={user?.role === 'Attendee'}
                    onChange={(e) => {
                      if (user?.role !== 'Attendee') {
                        setFormData({ ...formData, email: e.target.value });
                      }
                    }}
                    onBlur={() => setTouched({ ...touched, email: true })}
                    placeholder="priya@email.com"
                    className={`w-full px-4 py-2.5 text-base rounded-lg border transition-colors ${
                      user?.role === 'Attendee'
                        ? 'bg-slate-100 text-slate-600 border-slate-200 cursor-not-allowed'
                        : emailError 
                        ? 'border-red-300 focus:border-red-500 focus:ring-1 focus:ring-red-500 bg-red-50/20' 
                        : touched.email && !validateEmail(formData.email)
                        ? 'border-green-300 focus:border-green-500 focus:ring-1 focus:ring-green-500 bg-green-50/10'
                        : 'border-slate-200 focus:border-blue-500 focus:ring-1 focus:ring-blue-500'
                    }`}
                  />
                  {touched.email && !validateEmail(formData.email) && (
                    <CheckCircle size={18} className="absolute right-3.5 top-3 text-green-600" />
                  )}
                </div>
                {emailError && (
                  <p className="text-sm text-red-600 mt-1 flex items-center gap-1 font-medium">
                    <AlertCircle size={14} />
                    <span>{emailError}</span>
                  </p>
                )}
              </div>

              <div>
                <label className="block text-base font-semibold text-slate-700 mb-1.5">
                  Phone Number <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <input
                    type="text"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    onBlur={() => setTouched({ ...touched, phone: true })}
                    placeholder="9876543210"
                    className={`w-full px-4 py-2.5 text-base rounded-lg border transition-colors ${
                      phoneError 
                        ? 'border-red-300 focus:border-red-500 focus:ring-1 focus:ring-red-500 bg-red-50/20' 
                        : touched.phone && !validatePhone(formData.phone)
                        ? 'border-green-300 focus:border-green-500 focus:ring-1 focus:ring-green-500 bg-green-50/10'
                        : 'border-slate-200 focus:border-blue-500 focus:ring-1 focus:ring-blue-500'
                    }`}
                  />
                  {touched.phone && !validatePhone(formData.phone) && (
                    <CheckCircle size={18} className="absolute right-3.5 top-3 text-green-600" />
                  )}
                </div>
                {phoneError && (
                  <p className="text-sm text-red-600 mt-1 flex items-center gap-1 font-medium">
                    <AlertCircle size={14} />
                    <span>{phoneError}</span>
                  </p>
                )}
              </div>
            </div>

            {/* Event Dropdown */}
            <div>
              <label htmlFor="reg-event-select" className="block text-base font-semibold text-slate-700 mb-1.5">
                Event <span className="text-red-500">*</span>
              </label>
              <select
                id="reg-event-select"
                aria-label="Select Event"
                value={formData.event_id}
                onChange={(e) => setFormData({ ...formData, event_id: e.target.value })}
                className="w-full px-4 py-2.5 text-base rounded-lg border border-slate-200 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 bg-white"
              >
                <option value="">Select an upcoming event</option>
                {upcomingEvents.map(e => (
                  <option key={e.id} value={e.id}>
                    {e.name} • {e.date} {e.venue ? `(${e.venue.name})` : ''}
                  </option>
                ))}
              </select>
            </div>

            {/* Category Radio Group */}
            <div>
              <label className="block text-base font-semibold text-slate-700 mb-2">
                Attendee Category <span className="text-red-500">*</span>
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                {CATEGORIES.map(cat => {
                  const isChecked = formData.category === cat.name;
                  return (
                    <label
                      key={cat.name}
                      className={`flex items-center gap-2.5 p-3 rounded-lg border cursor-pointer transition-all ${
                        isChecked 
                          ? 'border-blue-600 bg-blue-50/60 font-semibold text-blue-900 shadow-sm'
                          : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                      }`}
                    >
                      <input
                        type="radio"
                        name="category"
                        value={cat.name}
                        checked={isChecked}
                        onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                        className="text-blue-600 focus:ring-blue-500"
                      />
                      <span className="text-base">{cat.name}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            {/* Submit Button */}
            <div className="pt-2">
              <button
                type="submit"
                disabled={isSubmitting || isEventFull}
                className="w-full py-3 px-6 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-base rounded-lg shadow-sm transition-colors flex items-center justify-center gap-2"
              >
                <UserPlus size={18} />
                <span>{isSubmitting ? 'Registering...' : isEventFull ? 'Event full' : 'Register Attendee'}</span>
              </button>
            </div>
          </form>
        </div>

        {/* Right Card: Event Details & Category Legend */}
        <div className="lg:col-span-5 space-y-6">
          {/* Selected Event Card */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
            <h3 className="text-lg font-bold text-[#0b1f3a] mb-4 flex items-center gap-2">
              <Calendar size={18} className="text-blue-600" />
              <span>Event Details</span>
            </h3>

            {selectedEvent ? (
              <div className="space-y-3.5 text-base">
                <div className="p-3 bg-slate-50 rounded-lg">
                  <div className="font-bold text-slate-900 text-lg">{selectedEvent.name}</div>
                  <div className="text-slate-500 text-sm mt-0.5">{selectedEvent.type} Event</div>
                </div>

                <div className="flex items-center gap-2.5 text-slate-700">
                  <Calendar size={17} className="text-slate-400 shrink-0" />
                  <span>{selectedEvent.date} • {selectedEvent.start_time} - {selectedEvent.end_time}</span>
                </div>

                <div className="flex items-center gap-2.5 text-slate-700">
                  <MapPin size={17} className="text-slate-400 shrink-0" />
                  <span>{selectedEvent.venue ? `${selectedEvent.venue.name}, ${selectedEvent.venue.location}` : 'Venue unassigned'}</span>
                </div>

                <div className="flex items-center gap-2.5 text-slate-700">
                  <Users size={17} className="text-slate-400 shrink-0" />
                  <span>Capacity: {totalCapacity} attendees</span>
                </div>

                <div className={`p-3 rounded-lg border flex items-center justify-between text-sm font-semibold ${
                  isEventFull ? 'bg-red-50 border-red-200 text-red-700' : 'bg-blue-50 border-blue-200 text-blue-700'
                }`}>
                  <span>Seats left: {seatsLeft} of {totalCapacity}</span>
                  {isEventFull && (
                    <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-red-600 text-white">
                      Event full
                    </span>
                  )}
                </div>
              </div>
            ) : (
              <div className="p-8 text-center text-slate-400 text-base">
                Select an event from the form to view schedule and venue information.
              </div>
            )}
          </div>

          {/* Category Legend */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
            <h3 className="text-lg font-bold text-[#0b1f3a] mb-3 flex items-center gap-2">
              <Tag size={18} className="text-blue-600" />
              <span>Category Badges</span>
            </h3>
            <div className="grid grid-cols-2 gap-2 text-sm">
              {CATEGORIES.map(c => (
                <div key={c.name} className={`px-2.5 py-1.5 rounded-md border text-center font-medium ${c.color}`}>
                  {c.name} Pass
                </div>
              ))}
            </div>
            <div className="mt-4 p-3 bg-blue-50 border border-blue-100 rounded-lg flex items-start gap-2 text-sm text-blue-800">
              <Info size={16} className="shrink-0 mt-0.5" />
              <span>Tickets are generated with a unique digital QR verification code.</span>
            </div>
          </div>
        </div>
      </div>

      {/* Registrations Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-[#0b1f3a]">Registered Attendees</h2>
            <p className="text-sm text-slate-500 mt-0.5">Showing {filteredAttendees.length} of {attendees.length} registrations</p>
          </div>

          {/* Search Box */}
          <div className="relative w-full sm:w-72">
            <Search className="absolute left-3.5 top-3 text-slate-400" size={17} />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              placeholder="Search by name, email, ticket..."
              className="w-full pl-10 pr-3.5 py-2 text-base rounded-lg border border-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          </div>
        </div>

        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Registered attendees table">
          <table className="w-full text-left text-base">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-slate-600 font-semibold text-sm">
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Ticket</th>
                <th className="py-3 px-4">Full Name</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4">Event</th>
                <th className="py-3 px-4">Registered Date</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pagedAttendees.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-12 text-center text-slate-400 text-base">
                    No registrations found.
                  </td>
                </tr>
              ) : (
                pagedAttendees.map((att) => {
                  const regId = `REG${String(att.id).padStart(3, '0')}`;
                  const isOwner = user?.email && att.email.toLowerCase() === user.email.toLowerCase();
                  const canCancel = (user?.role === 'Admin' || user?.role === 'Organizer' || isOwner) && att.status === 'Confirmed';
                  const canDelete = user?.role === 'Admin';

                  return (
                    <tr key={att.id} className="hover:bg-slate-50 transition-colors">
                      <td className="py-3 px-4 font-mono text-slate-500 font-medium text-sm">{regId}</td>
                      <td className="py-3 px-4 font-mono font-bold text-blue-600 text-sm">{att.ticket_id}</td>
                      <td className="py-3 px-4 font-semibold text-slate-900">{att.full_name}</td>
                      <td className="py-3 px-4 text-slate-600">{att.email}</td>
                      <td className="py-3 px-4">
                        <span className="inline-block px-2 py-0.5 rounded text-xs font-semibold bg-slate-100 text-slate-700">
                          {att.category}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-slate-800 font-medium">{att.event_name || 'Event #' + att.event_id}</td>
                      <td className="py-3 px-4 text-slate-500 font-mono text-sm">{att.registered_at ? att.registered_at.slice(0, 16) : '—'}</td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-sm font-medium ${
                          att.status === 'Confirmed'
                            ? 'bg-green-100 text-green-700'
                            : 'bg-red-100 text-red-700'
                        }`}>
                          {att.status}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center justify-center gap-1.5">
                          {/* View Ticket */}
                          <button
                            onClick={() => {
                              if (onViewTicket) onViewTicket(att);
                              else if (setActiveTab) setActiveTab('tickets');
                            }}
                            title="View Ticket"
                            aria-label="View Ticket"
                            className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-md transition-colors"
                          >
                            <Ticket size={16} />
                          </button>

                          {/* Cancel Registration */}
                          {canCancel && (
                            <button
                              onClick={() => handleCancelRegistration(att.id)}
                              title="Cancel Registration"
                              aria-label="Cancel Registration"
                              className="p-1.5 bg-amber-50 hover:bg-amber-100 text-amber-700 rounded-md transition-colors"
                            >
                              <Ban size={16} />
                            </button>
                          )}

                          {/* Delete Attendee (Admin only) */}
                          {canDelete && (
                            <button
                              onClick={() => handleDeleteAttendee(att.id)}
                              title="Delete Record"
                              aria-label="Delete Record"
                              className="p-1.5 bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
                            >
                              <Trash2 size={16} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Controls */}
        {totalPages > 1 && (
          <div className="p-4 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {currentPage} of {totalPages} ({filteredAttendees.length} total)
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
