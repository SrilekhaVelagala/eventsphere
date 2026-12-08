import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  CalendarClock, CheckCircle2, AlertOctagon, 
  Search, AlertTriangle, Edit3, Trash2, X, Calendar,
  Clock, MapPin, Users, ChevronLeft, ChevronRight, Check
} from 'lucide-react';
import { todayISO, getLocalDateISO } from '../utils/date';
import { apiFetch, errText } from '../utils/api';

const API_EVENTS = `${API_BASE_URL}/api/events`;
const API_VENUES = `${API_BASE_URL}/api/venues`;
const API_CHECK = `${API_BASE_URL}/api/check-conflict`;



export default function SchedulingView({ readOnly = false }) {
  const [events, setEvents] = useState([]);
  const [venues, setVenues] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Form State
  const initialScheduleState = {
    name: '',
    type: 'Conference',
    venue_id: '',
    date: todayISO(),
    start_time: '10:00',
    end_time: '13:00',
    expected_attendees: 100,
    budget: 25000,
  };
  const [scheduleData, setScheduleData] = useState(initialScheduleState);

  // Calendar State
  const [calendarDate, setCalendarDate] = useState(new Date());

  // Check result state: null | { conflict: boolean, message: string, venue: any }
  const [checkResult, setCheckResult] = useState(null);
  const [checkError, setCheckError] = useState('');
  const [isChecking, setIsChecking] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState('');

  // Edit modal state
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [editingEventId, setEditingEventId] = useState(null);
  const [editFormData, setEditFormData] = useState(initialScheduleState);
  const [editErrorMessage, setEditErrorMessage] = useState('');

  const loadAll = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [evRes, vnRes] = await Promise.all([apiFetch(API_EVENTS), apiFetch(API_VENUES)]);
      if (evRes.ok) {
        const evData = await evRes.json();
        setEvents(evData);
      }
      if (vnRes.ok) {
        const vnData = await vnRes.json();
        setVenues(vnData);
        if (!scheduleData.venue_id && vnData.length > 0) {
          const firstAvail = vnData.find((v) => v.availability !== 'Maintenance') || vnData[0];
          setScheduleData((prev) => ({ ...prev, venue_id: String(firstAvail.id) }));
        }
      }
    } catch (err) {
      console.error(err);
      setError('Failed to load data. Check that the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleInputChange = (field, value) => {
    setCheckResult(null);
    setCheckError('');
    setSaveSuccess('');
    setScheduleData((prev) => {
      const updated = { ...prev, [field]: value };
      if (field === 'date' && value) {
        const parts = value.split('-');
        if (parts.length === 3) {
          setCalendarDate(new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10)));
        }
      }
      return updated;
    });
  };

  // Check Availability button
  const handleCheckAvailability = async () => {
    setCheckError('');
    setCheckResult(null);
    setSaveSuccess('');

    if (!scheduleData.name.trim()) {
      setCheckError('Please enter an event name.');
      return;
    }

    const venueId = parseInt(scheduleData.venue_id, 10);
    if (!scheduleData.venue_id || isNaN(venueId)) {
      setCheckError('Please select a venue to check availability.');
      return;
    }

    const attendees = parseInt(scheduleData.expected_attendees, 10);
    const budget = parseFloat(scheduleData.budget);

    if (isNaN(attendees) || attendees < 1) {
      setCheckError('Please enter a valid number of expected attendees (at least 1).');
      return;
    }
    if (isNaN(budget) || budget < 0) {
      setCheckError('Please enter a valid budget (0 or more).');
      return;
    }

    const selectedVenue = venues.find((v) => v.id === venueId);
    if (selectedVenue && attendees > selectedVenue.capacity) {
      setCheckError('Selected venue does not have sufficient capacity.');
      return;
    }

    if (selectedVenue && selectedVenue.availability === 'Maintenance') {
      setCheckError('Selected venue is under maintenance.');
      return;
    }

    if (scheduleData.end_time <= scheduleData.start_time) {
      setCheckError('End time must be after start time.');
      return;
    }

    setIsChecking(true);
    try {
      const res = await apiFetch(API_CHECK, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          venue_id: venueId,
          date: scheduleData.date,
          start_time: scheduleData.start_time,
          end_time: scheduleData.end_time,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setCheckError(errText(data.detail, 'Failed to check venue availability.'));
        return;
      }

      setCheckResult({
        conflict: data.conflict,
        message: data.message,
        venue: selectedVenue,
      });
    } catch (err) {
      setCheckError('Failed to run conflict check. Ensure the backend is running.');
    } finally {
      setIsChecking(false);
    }
  };

  // Schedule Event button (activated from availability result panel)
  const handleScheduleEvent = async () => {
    const venueId = parseInt(scheduleData.venue_id, 10);
    const attendees = parseInt(scheduleData.expected_attendees, 10);
    const budget = parseFloat(scheduleData.budget);

    setIsSaving(true);
    try {
      const res = await apiFetch(API_EVENTS, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...scheduleData,
          venue_id: venueId,
          expected_attendees: attendees,
          budget: budget,
          status: 'Confirmed',
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setCheckError(errText(data.detail, 'Failed to schedule event.'));
        setCheckResult(null);
        return;
      }

      setSaveSuccess(`Event "${scheduleData.name}" has been successfully scheduled!`);
      setCheckResult(null);
      setScheduleData((prev) => ({
        ...prev,
        name: '',
      }));
      loadAll();
    } catch (err) {
      setCheckError('Failed to save scheduled event.');
    } finally {
      setIsSaving(false);
    }
  };

  // Handle Edit Event Modal
  const handleOpenEdit = (evt) => {
    setEditingEventId(evt.id);
    setEditFormData({
      name: evt.name,
      type: evt.type,
      venue_id: evt.venue ? String(evt.venue.id) : (evt.venue_id ? String(evt.venue_id) : ''),
      date: evt.date,
      start_time: evt.start_time || '10:00',
      end_time: evt.end_time || '13:00',
      expected_attendees: evt.expected_attendees,
      budget: evt.budget ?? '',
      status: evt.status,
    });
    setEditErrorMessage('');
    setIsEditModalOpen(true);
  };

  const handleEditSubmit = async (e) => {
    e.preventDefault();
    setEditErrorMessage('');

    const attendees = parseInt(editFormData.expected_attendees, 10);
    const budget = parseFloat(editFormData.budget);
    const venueId = editFormData.venue_id ? parseInt(editFormData.venue_id, 10) : null;

    if (isNaN(attendees) || attendees < 1) {
      setEditErrorMessage('Expected attendees must be at least 1.');
      return;
    }
    if (isNaN(budget) || budget < 0) {
      setEditErrorMessage('Budget must be 0 or more.');
      return;
    }

    if (venueId) {
      const selectedVenue = venues.find((v) => v.id === venueId);
      if (selectedVenue && attendees > selectedVenue.capacity) {
        setEditErrorMessage('Selected venue does not have sufficient capacity.');
        return;
      }
    }

    try {
      const res = await apiFetch(`${API_EVENTS}/${editingEventId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...editFormData,
          venue_id: venueId,
          expected_attendees: attendees,
          budget: budget,
        }),
      });

      if (!res.ok) {
        const errorData = await res.json();
        setEditErrorMessage(errText(errorData.detail, 'Failed to update scheduled event.'));
        return;
      }

      setIsEditModalOpen(false);
      loadAll();
    } catch (err) {
      setEditErrorMessage('Failed to connect to backend server.');
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Cancel and remove this scheduled event?')) return;
    try {
      const res = await apiFetch(`${API_EVENTS}/${id}`, { method: 'DELETE' });
      if (!res.ok) {
        const errorData = await res.json();
        setError(errText(errorData.detail, 'Failed to delete event'));
        return;
      }
      loadAll();
    } catch (err) {
      setError('Failed to load data. Check that the backend is running.');
    }
  };

  // Mini Calendar Calculations
  const year = calendarDate.getFullYear();
  const month = calendarDate.getMonth();
  const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
  ];
  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const daysInPrevMonth = new Date(year, month, 0).getDate();

  const calendarDays = [];
  for (let i = firstDay - 1; i >= 0; i--) {
    calendarDays.push({ day: daysInPrevMonth - i, isCurrentMonth: false });
  }
  for (let i = 1; i <= daysInMonth; i++) {
    const dStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(i).padStart(2, '0')}`;
    const hasEvent = events.some((e) => e.date === dStr);
    const isSelected = scheduleData.date === dStr;
    calendarDays.push({ day: i, isCurrentMonth: true, dateStr: dStr, hasEvent, isSelected });
  }
  const totalSlots = Math.ceil(calendarDays.length / 7) * 7;
  for (let i = 1; calendarDays.length < totalSlots; i++) {
    calendarDays.push({ day: i, isCurrentMonth: false });
  }

  const prevMonth = () => setCalendarDate(new Date(year, month - 1, 1));
  const nextMonth = () => setCalendarDate(new Date(year, month + 1, 1));

  const filteredEvents = events.filter((e) =>
    e.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    (e.venue && e.venue.name.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  const getTypeBadge = (type) => {
    switch (type) {
      case 'Social': return 'bg-purple-100 text-purple-700';
      case 'Business': return 'bg-blue-100 text-blue-700';
      case 'Internal': return 'bg-amber-100 text-amber-700';
      case 'Education': return 'bg-emerald-100 text-emerald-700';
      case 'Welfare': return 'bg-rose-100 text-rose-700';
      default: return 'bg-blue-50 text-blue-700';
    }
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'Confirmed':
      case 'Active':
        return 'bg-green-100 text-green-700';
      case 'Scheduled':
      case 'Planned':
        return 'bg-blue-100 text-blue-700';
      case 'Pending':
        return 'bg-amber-100 text-amber-700';
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  const selectedVenueObj = venues.find((v) => v.id === parseInt(scheduleData.venue_id, 10));

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-10">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Event Scheduling</h1>
        <p className="text-base text-slate-600 mt-1">
          Schedule your events by selecting date, time and venue. We'll check for conflicts and availability.
        </p>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-xl flex items-center gap-2">
          <AlertTriangle size={18} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Middle Top 3-Column Section matching Image 2 */}
      {!readOnly && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          
          {/* Column 1: Create New Event Schedule Form */}
          <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4">
            <h2 className="text-lg font-bold text-[#0b1f3a]">Create New Event Schedule</h2>

            {checkError && (
              <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0" />
                <span>{checkError}</span>
              </div>
            )}
            {saveSuccess && (
              <div className="p-3 bg-green-50 border border-green-200 text-green-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <CheckCircle2 size={16} className="shrink-0" />
                <span>{saveSuccess}</span>
              </div>
            )}

            <div className="space-y-3.5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="sched-event-name" className="block text-xs font-semibold text-slate-700 mb-1">
                    Event Name <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="sched-event-name"
                    aria-label="Event Name"
                    type="text"
                    required
                    placeholder="Enter event name"
                    value={scheduleData.name}
                    onChange={(e) => handleInputChange('name', e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-event-type" className="block text-xs font-semibold text-slate-700 mb-1">
                    Event Type <span className="text-rose-500">*</span>
                  </label>
                  <select
                    id="sched-event-type"
                    aria-label="Event Type"
                    value={scheduleData.type}
                    onChange={(e) => handleInputChange('type', e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 bg-white text-slate-800"
                  >
                    <option value="Conference">Conference</option>
                    <option value="Social">Social</option>
                    <option value="Business">Business</option>
                    <option value="Internal">Internal</option>
                    <option value="Education">Education</option>
                    <option value="Welfare">Welfare</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label htmlFor="sched-event-date" className="block text-xs font-semibold text-slate-700 mb-1">
                    Date <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="sched-event-date"
                    aria-label="Date"
                    type="date"
                    required
                    min={todayISO()}
                    value={scheduleData.date}
                    onChange={(e) => handleInputChange('date', e.target.value)}
                    className="w-full px-2.5 py-2 text-sm rounded-lg border border-slate-200 bg-white text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-event-start" className="block text-xs font-semibold text-slate-700 mb-1">
                    Start Time <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="sched-event-start"
                    aria-label="Start Time"
                    type="time"
                    required
                    value={scheduleData.start_time}
                    onChange={(e) => handleInputChange('start_time', e.target.value)}
                    className="w-full px-2.5 py-2 text-sm rounded-lg border border-slate-200 bg-white text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-event-end" className="block text-xs font-semibold text-slate-700 mb-1">
                    End Time <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="sched-event-end"
                    aria-label="End Time"
                    type="time"
                    required
                    value={scheduleData.end_time}
                    onChange={(e) => handleInputChange('end_time', e.target.value)}
                    className="w-full px-2.5 py-2 text-sm rounded-lg border border-slate-200 bg-white text-slate-800"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="sched-event-venue" className="block text-xs font-semibold text-slate-700 mb-1">
                  Venue <span className="text-rose-500">*</span>
                </label>
                <select
                  id="sched-event-venue"
                  aria-label="Venue"
                  value={scheduleData.venue_id}
                  onChange={(e) => handleInputChange('venue_id', e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 bg-white text-slate-800"
                >
                  <option value="">-- Select Venue --</option>
                  {venues.map((v) => (
                    <option key={v.id} value={v.id} disabled={v.availability === 'Maintenance'}>
                      {v.name} (Capacity: {v.capacity}){v.availability === 'Maintenance' ? ' [Maintenance]' : ''}
                    </option>
                  ))}
                </select>
              </div>

              {(() => {
                const vId = parseInt(scheduleData.venue_id, 10);
                if (!vId || !scheduleData.date) return null;
                const existing = events.filter((e) => (e.venue_id === vId || e.venue?.id === vId) && e.date === scheduleData.date && e.status !== 'Cancelled');
                if (existing.length > 0) {
                  return (
                    <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800 space-y-1">
                      <div className="font-semibold flex items-center gap-1.5 text-amber-900">
                        <AlertTriangle size={14} className="shrink-0 text-amber-600" />
                        <span>Existing Bookings on {scheduleData.date}:</span>
                      </div>
                      <ul className="list-disc list-inside pl-1 text-[11px] space-y-0.5">
                        {existing.map((e) => (
                          <li key={e.id}>
                            <span className="font-medium text-slate-800">{e.name}</span>: {e.start_time || '09:00'} - {e.end_time || '17:00'}
                          </li>
                        ))}
                      </ul>
                    </div>
                  );
                }
                return null;
              })()}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="sched-expected-att" className="block text-xs font-semibold text-slate-700 mb-1">Expected Attendees</label>
                  <input
                    id="sched-expected-att"
                    aria-label="Expected Attendees"
                    type="number"
                    min="1"
                    value={scheduleData.expected_attendees}
                    onChange={(e) => handleInputChange('expected_attendees', e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-budget" className="block text-xs font-semibold text-slate-700 mb-1">Budget (₹)</label>
                  <input
                    id="sched-budget"
                    aria-label="Budget in rupees"
                    type="number"
                    min="0"
                    value={scheduleData.budget}
                    onChange={(e) => handleInputChange('budget', e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
              </div>

              <button
                type="button"
                onClick={handleCheckAvailability}
                disabled={isChecking}
                className="w-full mt-2 py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-lg flex items-center justify-center gap-2 transition-colors shadow-xs"
              >
                <Calendar size={16} />
                <span>{isChecking ? 'Checking Conflicts...' : 'Check Availability'}</span>
              </button>
            </div>
          </div>

          {/* Column 2: Mini Calendar */}
          <div className="lg:col-span-3 bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-[#0b1f3a]">
                {monthNames[month]} {year}
              </h3>
              <div className="flex items-center gap-1">
                <button onClick={prevMonth} aria-label="Previous month" className="p-1 hover:bg-slate-100 rounded text-slate-500">
                  <ChevronLeft size={16} />
                </button>
                <button onClick={nextMonth} aria-label="Next month" className="p-1 hover:bg-slate-100 rounded text-slate-500">
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-7 text-center text-[11px] font-semibold text-slate-600">
              <div>Sun</div><div>Mon</div><div>Tue</div><div>Wed</div><div>Thu</div><div>Fri</div><div>Sat</div>
            </div>

            <div className="grid grid-cols-7 gap-1 text-center text-xs">
              {calendarDays.map((cell, idx) => (
                <div
                  key={idx}
                  onClick={() => {
                    if (cell.isCurrentMonth && cell.dateStr) {
                      handleInputChange('date', cell.dateStr);
                    }
                  }}
                  className={`h-7 flex flex-col items-center justify-center rounded cursor-pointer transition-colors ${
                    cell.isCurrentMonth
                      ? cell.isSelected
                        ? 'bg-blue-600 text-white font-bold'
                        : 'text-slate-800 hover:bg-blue-50'
                      : 'text-slate-600'
                  }`}
                >
                  <span>{cell.day}</span>
                  {cell.hasEvent && !cell.isSelected && (
                    <span className="w-1 h-1 rounded-full bg-emerald-500 -mt-0.5"></span>
                  )}
                </div>
              ))}
            </div>

            <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-emerald-500"></span> Available
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-rose-500"></span> Booked
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-blue-600"></span> Selected
              </span>
            </div>
          </div>

          {/* Column 3: Availability Result & Schedule Button matching Image 2 */}
          <div className="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-6 flex flex-col justify-between">
            {checkResult ? (
              checkResult.conflict ? (
                // Conflict Result
                <div className="space-y-4">
                  <div className="flex items-center gap-2.5 text-red-600">
                    <div className="w-9 h-9 rounded-full bg-red-100 flex items-center justify-center">
                      <AlertOctagon size={20} />
                    </div>
                    <div>
                      <h3 className="font-bold text-base leading-tight">Venue Conflict!</h3>
                      <p className="text-xs text-slate-500">Venue is already booked during this time.</p>
                    </div>
                  </div>

                  <div className="p-3 bg-red-50/70 border border-red-200 rounded-lg text-xs text-red-700 leading-relaxed">
                    {checkResult.message}
                  </div>
                </div>
              ) : (
                // Available Result matching Image 2
                <div className="space-y-4">
                  <div className="flex items-center gap-2.5 text-green-700">
                    <div className="w-9 h-9 rounded-full bg-green-100 text-green-600 flex items-center justify-center">
                      <CheckCircle2 size={20} />
                    </div>
                    <div>
                      <h3 className="font-bold text-base leading-tight">Venue Available!</h3>
                      <p className="text-xs text-slate-500">No conflicts found for the selected date and time.</p>
                    </div>
                  </div>

                  <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-100 space-y-2 text-xs">
                    <div className="flex items-center gap-2 text-slate-700">
                      <MapPin size={14} className="text-slate-400" />
                      <div>
                        <span className="text-[10px] uppercase text-slate-400 font-semibold block">Venue</span>
                        <strong className="text-slate-800">{checkResult.venue?.name || 'Selected Venue'}</strong>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-slate-700">
                      <Clock size={14} className="text-slate-400" />
                      <div>
                        <span className="text-[10px] uppercase text-slate-400 font-semibold block">Time Slot</span>
                        <span className="text-slate-800">{scheduleData.start_time} - {scheduleData.end_time}</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-slate-700">
                      <Users size={14} className="text-slate-400" />
                      <div>
                        <span className="text-[10px] uppercase text-slate-400 font-semibold block">Capacity</span>
                        <span className="text-slate-800">{checkResult.venue?.capacity} pax</span>
                      </div>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={handleScheduleEvent}
                    disabled={isSaving}
                    className="w-full py-2.5 px-4 bg-emerald-50 hover:bg-emerald-100 border border-emerald-300 text-emerald-800 font-semibold text-sm rounded-lg flex items-center justify-center gap-2 transition-colors shadow-xs"
                  >
                    <Check size={16} />
                    <span>{isSaving ? 'Scheduling...' : '✓ Schedule Event'}</span>
                  </button>
                </div>
              )
            ) : (
              // Initial Guidance State
              <div className="text-center py-8 space-y-3">
                <div className="w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mx-auto">
                  <CalendarClock size={24} />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-slate-800">Check Availability</h3>
                  <p className="text-xs text-slate-500 mt-1 max-w-xs mx-auto">
                    Fill the event schedule details on the left, then click <strong>Check Availability</strong> to test for venue conflicts.
                  </p>
                </div>
              </div>
            )}
          </div>

        </div>
      )}

      {/* Bottom Section: Scheduled Events Table matching Image 2 */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 sm:p-5 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 border-b border-slate-100 bg-slate-50/40">
          <h2 className="text-xl font-bold text-[#0b1f3a]">Scheduled Events</h2>

          <div className="relative w-64 max-w-xs">
            <Search className="absolute left-3.5 top-3 text-slate-400" size={17} />
            <input
              type="text"
              placeholder="Search events..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-base">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-sm">
                <th className="py-3 px-4 w-12">#</th>
                <th className="py-3 px-4">Event Name</th>
                <th className="py-3 px-4">Date & Time</th>
                <th className="py-3 px-4">Venue</th>
                <th className="py-3 px-4">Status</th>
                {!readOnly && <th className="py-3 px-4 text-center">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredEvents.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-400 text-base">
                    No scheduled events found.
                  </td>
                </tr>
              ) : (
                filteredEvents.map((evt, idx) => (
                  <tr key={evt.id} className="hover:bg-slate-50 transition-colors">
                    <td className="py-3 px-4 text-base text-slate-400 font-mono">{idx + 1}</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-900 text-base">{evt.name}</span>
                        <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-semibold ${getTypeBadge(evt.type)}`}>
                          {evt.type}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-slate-600 text-sm font-mono">
                      {evt.date} <span className="text-slate-400">{evt.start_time} - {evt.end_time}</span>
                    </td>
                    <td className="py-3 px-4 text-slate-700 text-sm">
                      {evt.venue ? evt.venue.name : 'Unassigned'}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`inline-flex px-2.5 py-0.5 rounded-full text-sm font-medium ${getStatusBadge(evt.status)}`}>
                        {evt.status || 'Confirmed'}
                      </span>
                    </td>
                    {!readOnly && (
                      <td className="py-3 px-4 text-center">
                        <div className="inline-flex items-center justify-center gap-1.5">
                          <button
                            onClick={() => handleOpenEdit(evt)}
                            className="p-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors"
                            title="Edit scheduled event"
                            aria-label="Edit scheduled event"
                          >
                            <Edit3 size={15} />
                          </button>
                          <button
                            onClick={() => handleDelete(evt.id)}
                            className="p-1.5 bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
                            title="Delete"
                            aria-label="Delete scheduled event"
                          >
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Showing X of Y events line & Pagination matching Image 2 */}
        <div className="px-6 py-3.5 border-t border-slate-100 flex items-center justify-between text-sm text-slate-500 bg-slate-50/30">
          <span>Showing 1 to {filteredEvents.length} of {events.length} events</span>
          <div className="flex items-center gap-1">
            <button aria-label="Previous page" className="p-1 rounded border border-slate-200 bg-white text-slate-400 hover:bg-slate-50">
              <ChevronLeft size={16} />
            </button>
            <span className="px-2.5 py-0.5 rounded bg-blue-600 text-white font-semibold text-xs">1</span>
            <button aria-label="Next page" className="p-1 rounded border border-slate-200 bg-white text-slate-400 hover:bg-slate-50">
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </div>

      {/* Edit Modal */}
      {isEditModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="bg-white rounded-xl w-full max-w-lg border border-slate-200 shadow-xl overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <h2 className="text-xl font-bold text-[#0b1f3a]">Edit Scheduled Event</h2>
              <button type="button" aria-label="Close dialog" onClick={() => setIsEditModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X size={20} />
              </button>
            </div>

            {editErrorMessage && (
              <div className="mx-6 mt-4 p-3.5 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0" />
                <span>{editErrorMessage}</span>
              </div>
            )}

            <form onSubmit={handleEditSubmit} className="p-6 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2">
                  <label htmlFor="sched-edit-name" className="block text-sm font-semibold text-slate-700 mb-1">Event Name</label>
                  <input
                    id="sched-edit-name"
                    aria-label="Event Name"
                    type="text"
                    required
                    value={editFormData.name}
                    onChange={(e) => setEditFormData({ ...editFormData, name: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-edit-type" className="block text-sm font-semibold text-slate-700 mb-1">Type</label>
                  <select
                    id="sched-edit-type"
                    aria-label="Event Type"
                    value={editFormData.type}
                    onChange={(e) => setEditFormData({ ...editFormData, type: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                  >
                    <option value="Conference">Conference</option>
                    <option value="Social">Social</option>
                    <option value="Business">Business</option>
                    <option value="Internal">Internal</option>
                    <option value="Education">Education</option>
                    <option value="Welfare">Welfare</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="sched-edit-venue" className="block text-sm font-semibold text-slate-700 mb-1">Venue</label>
                  <select
                    id="sched-edit-venue"
                    aria-label="Venue"
                    value={editFormData.venue_id}
                    onChange={(e) => setEditFormData({ ...editFormData, venue_id: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                  >
                    <option value="">-- Unassigned --</option>
                    {venues.map((v) => (
                      <option key={v.id} value={v.id} disabled={v.availability === 'Maintenance'}>
                        {v.name} ({v.capacity} pax){v.availability === 'Maintenance' ? ' [Maintenance]' : ''}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="sched-edit-date" className="block text-sm font-semibold text-slate-700 mb-1">Date</label>
                  <input
                    id="sched-edit-date"
                    aria-label="Date"
                    type="date"
                    required
                    value={editFormData.date}
                    onChange={(e) => setEditFormData({ ...editFormData, date: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-edit-status" className="block text-sm font-semibold text-slate-700 mb-1">Status</label>
                  <select
                    id="sched-edit-status"
                    aria-label="Status"
                    value={editFormData.status}
                    onChange={(e) => setEditFormData({ ...editFormData, status: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                  >
                    <option value="Confirmed">Confirmed</option>
                    <option value="Scheduled">Scheduled</option>
                    <option value="Pending">Pending</option>
                    <option value="Cancelled">Cancelled</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="sched-edit-start" className="block text-sm font-semibold text-slate-700 mb-1">Start Time</label>
                  <input
                    id="sched-edit-start"
                    aria-label="Start Time"
                    type="time"
                    required
                    value={editFormData.start_time}
                    onChange={(e) => setEditFormData({ ...editFormData, start_time: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
                <div>
                  <label htmlFor="sched-edit-end" className="block text-sm font-semibold text-slate-700 mb-1">End Time</label>
                  <input
                    id="sched-edit-end"
                    aria-label="End Time"
                    type="time"
                    required
                    value={editFormData.end_time}
                    onChange={(e) => setEditFormData({ ...editFormData, end_time: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsEditModalOpen(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-medium transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium transition-colors shadow-xs"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}