import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Plus, Edit3, Trash2, Calendar, MapPin, 
  Search, X, AlertTriangle, Filter, Eye, CalendarDays, Box, ChevronLeft, ChevronRight
} from 'lucide-react';
import { todayISO, getLocalDateISO } from '../utils/date';
import { apiFetch, errText, formatINR } from '../utils/api';


const API_EVENTS = `${API_BASE_URL}/api/events`;
const API_VENUES = `${API_BASE_URL}/api/venues`;
const API_RESOURCES = `${API_BASE_URL}/api/resources`;
const API_ALLOCATIONS = `${API_BASE_URL}/api/allocations`;



export default function EventManagement({ readOnly = false, user, onRegisterForEvent }) {
  const today = todayISO();
  const [events, setEvents] = useState([]);
  const [venues, setVenues] = useState([]);
  const [resources, setResources] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterType, setFilterType] = useState('All');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [attendeeRegistrations, setAttendeeRegistrations] = useState([]);
  const [vendorAssignmentsMap, setVendorAssignmentsMap] = useState({});
  const [statusMessage, setStatusMessage] = useState('');
  
  // Panels state matching Image 4
  const [showAddForm, setShowAddForm] = useState(true);
  const [editingEventId, setEditingEventId] = useState(null);
  const [addErrorMessage, setAddErrorMessage] = useState('');
  const [editErrorMessage, setEditErrorMessage] = useState('');

  // Event Details Modal state
  const [detailEvent, setDetailEvent] = useState(null);
  const [detailAllocs, setDetailAllocs] = useState([]);
  const [detailSummary, setDetailSummary] = useState(null);
  const [detailBudget, setDetailBudget] = useState(null);


  const initialAddState = {
    name: '',
    type: 'Conference',
    date: '',
    start_time: '09:00',
    end_time: '17:00',
    expected_attendees: 100,
    budget: 50000,
    status: 'Planned',
    description: '',
    venue_id: '',
  };
  const [addFormData, setAddFormData] = useState(initialAddState);

  const [editFormData, setEditFormData] = useState(initialAddState);

  const fetchData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const promises = [
        apiFetch(API_EVENTS),
        apiFetch(API_VENUES)
      ];
      if (user?.role !== 'Attendee' && user?.role !== 'Vendor') {
        promises.push(apiFetch(API_RESOURCES).catch(() => ({ ok: false })));
      }
      const [eventsRes, venuesRes, resRes] = await Promise.all(promises);
      if (eventsRes.ok) {
        const evData = await eventsRes.json();
        setEvents(evData);
        // Default select first event for edit preview if not set
        if (!editingEventId && evData.length > 0) {
          const first = evData[0];
          setEditingEventId(first.id);
          setEditFormData({
            name: first.name,
            type: first.type,
            date: first.date,
            start_time: first.start_time || '09:00',
            end_time: first.end_time || '17:00',
            expected_attendees: first.expected_attendees,
            budget: first.budget,
            status: first.status,
            description: first.description || '',
            venue_id: first.venue ? first.venue.id : '',
          });
        }
      }
      if (venuesRes.ok) setVenues(await venuesRes.json());
      if (resRes && resRes.ok) setResources(await resRes.json());

      if (user?.role === 'Attendee') {
        const attRes = await apiFetch(`${API_BASE_URL}/api/attendees`);
        if (attRes.ok) setAttendeeRegistrations(await attRes.json());
      } else if (user?.role === 'Vendor' && user?.vendor_id) {
        const vRes = await apiFetch(`${API_BASE_URL}/api/vendors/${user.vendor_id}`);
        if (vRes.ok) {
          const vData = await vRes.json();
          const map = {};
          (vData.assignments || []).forEach(a => {
            map[a.event_id] = a;
          });
          setVendorAssignmentsMap(map);
        }
      }
    } catch (err) {
      console.error('Error fetching data:', err);
      setError('Failed to load data. Check that the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Summary Metrics
  const totalEvents = events.length;
  const upcomingEvents = events.filter(
    (e) => e.date >= today && e.status !== 'Cancelled' && e.status !== 'Completed'
  ).length;
  const availableVenues = venues.filter((v) => v.availability !== 'Maintenance').length;
  const totalResourcesUnits = resources.reduce((sum, r) => sum + (r.total_quantity || 0), 0);

  const summaryStats = [
    { label: 'Total Events', value: totalEvents, icon: Calendar, bg: 'bg-blue-50', iconBg: 'bg-blue-100 text-blue-600', numColor: 'text-blue-600' },
    { label: 'Upcoming Events', value: upcomingEvents, icon: CalendarDays, bg: 'bg-green-50', iconBg: 'bg-green-100 text-green-600', numColor: 'text-green-600' },
    { label: 'Available Venues', value: availableVenues, icon: MapPin, bg: 'bg-purple-50', iconBg: 'bg-purple-100 text-purple-600', numColor: 'text-purple-600' },
    { label: 'Resources', value: totalResourcesUnits, icon: Box, bg: 'bg-orange-50', iconBg: 'bg-orange-100 text-orange-600', numColor: 'text-orange-600' },
  ];


  const handleVendorStatusChange = async (assignmentId, newStatus, eventId) => {
    if (!assignmentId) return;
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/vendors/assignments/${assignmentId}/status`, {
        method: 'PUT',
        body: JSON.stringify({ service_status: newStatus })
      });
      if (res.ok) {
        setVendorAssignmentsMap(prev => ({
          ...prev,
          [eventId]: {
            ...prev[eventId],
            service_status: newStatus
          }
        }));
        setStatusMessage('Service status updated!');
        setTimeout(() => setStatusMessage(''), 3000);
      } else {
        const data = await res.json().catch(() => ({}));
        alert(errText(data.detail, 'Failed to update service status'));
      }
    } catch (err) {
      alert('Error updating status');
    }
  };

  const openDetails = async (evt) => {
    setDetailEvent(evt);
    setDetailAllocs([]);
    setDetailSummary(null);
    setDetailBudget(null);
    if (user?.role === 'Attendee' || user?.role === 'Vendor') {
      return;
    }
    try {
      const [resAllocs, resSummary, resBudget] = await Promise.all([
        apiFetch(API_ALLOCATIONS).catch(() => ({ ok: false })),
        apiFetch(`${API_BASE_URL}/api/events/${evt.id}/summary`).catch(() => ({ ok: false })),
        apiFetch(`${API_BASE_URL}/api/events/${evt.id}/budget`).catch(() => ({ ok: false }))
      ]);
      if (resAllocs.ok) {
        const all = await resAllocs.json();
        setDetailAllocs(all.filter((a) => a.event_id === evt.id));
      }
      if (resSummary.ok) {
        const sum = await resSummary.json();
        setDetailSummary(sum);
      }
      if (resBudget && resBudget.ok) {
        const bud = await resBudget.json();
        setDetailBudget(bud);
      }
    } catch (err) {
      console.error('Failed to load event details:', err);
    }
  };


  const handleOpenAdd = () => {
    setShowAddForm(true);
    setAddFormData(initialAddState);
    setAddErrorMessage('');
    const addSection = document.getElementById('add-event-section');
    if (addSection) addSection.scrollIntoView({ behavior: 'smooth' });
  };

  const handleOpenEdit = (evt) => {
    setEditingEventId(evt.id);
    setEditFormData({
      name: evt.name,
      type: evt.type,
      date: evt.date,
      start_time: evt.start_time || '09:00',
      end_time: evt.end_time || '17:00',
      expected_attendees: evt.expected_attendees,
      budget: evt.budget,
      status: evt.status,
      description: evt.description || '',
      venue_id: evt.venue ? evt.venue.id : '',
    });
    setEditErrorMessage('');
    const editSection = document.getElementById('edit-event-section');
    if (editSection) editSection.scrollIntoView({ behavior: 'smooth' });
  };

  const handleAddSubmit = async (e) => {
    e.preventDefault();
    setAddErrorMessage('');

    const attendees = parseInt(addFormData.expected_attendees, 10);
    const budget = parseFloat(addFormData.budget);

    if (isNaN(attendees) || attendees < 1) {
      setAddErrorMessage('Please enter a valid number of expected attendees (at least 1).');
      return;
    }
    if (isNaN(budget) || budget < 0) {
      setAddErrorMessage('Please enter a valid budget (0 or more).');
      return;
    }

    if (addFormData.venue_id) {
      const selectedVenue = venues.find((v) => v.id === parseInt(addFormData.venue_id, 10));
      if (selectedVenue && attendees > selectedVenue.capacity) {
        setAddErrorMessage('Selected venue does not have sufficient capacity.');
        return;
      }
    }

    const payload = {
      ...addFormData,
      expected_attendees: attendees,
      budget: budget,
      venue_id: addFormData.venue_id ? parseInt(addFormData.venue_id, 10) : null,
    };

    try {
      const res = await apiFetch(API_EVENTS, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errorData = await res.json();
        setAddErrorMessage(errText(errorData.detail, 'Failed to save event'));
        return;
      }

      setAddFormData(initialAddState);
      fetchData();
    } catch (err) {
      setAddErrorMessage('Failed to connect to the backend server.');
    }
  };

  const handleEditSubmit = async (e) => {
    e.preventDefault();
    if (!editingEventId) return;
    setEditErrorMessage('');

    const attendees = parseInt(editFormData.expected_attendees, 10);
    const budget = parseFloat(editFormData.budget);

    if (isNaN(attendees) || attendees < 1) {
      setEditErrorMessage('Please enter a valid number of expected attendees (at least 1).');
      return;
    }
    if (isNaN(budget) || budget < 0) {
      setEditErrorMessage('Please enter a valid budget (0 or more).');
      return;
    }

    if (editFormData.venue_id) {
      const selectedVenue = venues.find((v) => v.id === parseInt(editFormData.venue_id, 10));
      if (selectedVenue && attendees > selectedVenue.capacity) {
        setEditErrorMessage('Selected venue does not have sufficient capacity.');
        return;
      }
    }

    const payload = {
      ...editFormData,
      expected_attendees: attendees,
      budget: budget,
      venue_id: editFormData.venue_id ? parseInt(editFormData.venue_id, 10) : null,
    };

    try {
      const res = await apiFetch(`${API_EVENTS}/${editingEventId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errorData = await res.json();
        setEditErrorMessage(errText(errorData.detail, 'Failed to update event'));
        return;
      }

      fetchData();
    } catch (err) {
      setEditErrorMessage('Failed to connect to the backend server.');
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Are you sure you want to delete this event?')) return;
    try {
      const res = await apiFetch(`${API_EVENTS}/${id}`, { method: 'DELETE' });
      if (!res.ok) {
        const errorData = await res.json();
        setError(errText(errorData.detail, 'Failed to delete event'));
        return;
      }
      if (editingEventId === id) setEditingEventId(null);
      fetchData();
    } catch (err) {
      setError('Failed to load data. Check that the backend is running.');
    }
  };

  const filteredEvents = events.filter((e) => {
    const matchesSearch = e.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (e.venue && e.venue.name.toLowerCase().includes(searchTerm.toLowerCase()));
    const matchesType = filterType === 'All' || e.type === filterType;
    return matchesSearch && matchesType;
  });

  const getDisplayStatus = (evt) => {
    if (evt.date < today && (evt.status === 'Planned' || evt.status === 'Active')) {
      return 'Completed';
    }
    return evt.status;
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'Active':
      case 'Confirmed':
      case 'Available':
        return 'bg-green-100 text-green-700';
      case 'Planned':
      case 'Scheduled':
        return 'bg-blue-100 text-blue-700';
      case 'Pending':
      case 'In Use':
        return 'bg-amber-100 text-amber-700';
      case 'Cancelled':
      case 'Booked':
      case 'Unavailable':
        return 'bg-red-100 text-red-700';
      case 'Completed':
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-10">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Event Management</h1>
        <p className="text-base text-slate-600 mt-1">Create, view and manage your events efficiently.</p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {summaryStats.map((s) => {
          const Icon = s.icon;
          return (
            <div key={s.label} className={`${s.bg} p-5 rounded-xl border border-slate-200 shadow-sm flex items-center gap-4`}>
              <div className={`w-12 h-12 rounded-full ${s.iconBg} flex items-center justify-center shrink-0 shadow-xs`}>
                <Icon size={22} />
              </div>
              <div>
                <div className="text-base font-medium text-slate-600">{s.label}</div>
                <div className={`text-3xl font-bold ${s.numColor} mt-0.5`}>{s.value}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Error banner */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-xl flex items-center gap-2">
          <AlertTriangle size={18} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {isLoading ? (
        <div className="p-12 text-center text-slate-400 font-medium text-base">Loading events...</div>
      ) : (
        /* Events Table Card matching Image 4 */
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 border-b border-slate-100 bg-slate-50/40">
            <h2 className="text-xl font-bold text-[#0b1f3a]">All Events</h2>

            <div className="flex items-center gap-3">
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

              {!readOnly && (
                <button
                  onClick={handleOpenAdd}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-lg transition-colors shadow-xs shrink-0"
                >
                  <Plus size={16} />
                  <span>Add Event</span>
                </button>
              )}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-base">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-sm">
                  <th className="py-3 px-4 w-12">#</th>
                  <th className="py-3 px-4">Event Name</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Time</th>
                  <th className="py-3 px-4">Expected Attendees</th>
                  {user?.role !== "Attendee" && user?.role !== "Vendor" && <th className="py-3 px-4">Budget (₹)</th>}
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredEvents.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="py-12 text-center text-slate-400 text-base">
                      No events found matching your criteria.
                    </td>
                  </tr>
                ) : (
                  filteredEvents.map((evt, idx) => (
                    <tr key={evt.id} className="hover:bg-slate-50 transition-colors">
                      <td className="py-3 px-4 text-base text-slate-600 font-mono">{idx + 1}</td>
                      <td className="py-3 px-4">
                        <button 
                          onClick={() => openDetails(evt)} 
                          className="font-semibold text-slate-900 hover:text-blue-600 hover:underline block text-left text-base" 
                          title="View details"
                        >
                          {evt.name}
                        </button>
                      </td>
                      <td className="py-3 px-4 text-slate-600 text-base">{evt.type}</td>
                      <td className="py-3 px-4 text-slate-600 text-base font-mono">{evt.date}</td>
                      <td className="py-3 px-4 text-slate-600 text-base font-mono">
                        {evt.start_time || '09:00'} - {evt.end_time || '17:00'}
                      </td>
                      <td className="py-3 px-4 text-slate-700 text-base font-semibold">{evt.expected_attendees}</td>
                                            {user?.role !== "Attendee" && user?.role !== "Vendor" && (
                        <td className="py-3 px-4 text-slate-800 text-base font-mono">
                          {evt.budget != null ? `₹${Number(evt.budget).toLocaleString()}` : "—"}
                        </td>
                      )}
                      <td className="py-3 px-4">
                        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-sm font-medium ${getStatusBadge(getDisplayStatus(evt))}`}>
                          {getDisplayStatus(evt)}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-center">
                        <div className="inline-flex items-center justify-center gap-2">
                          {/* Attendee Register / Registered badge */}
                          {user?.role === 'Attendee' && (() => {
                            const isReg = attendeeRegistrations.some(
                              (r) => r.event_id === evt.id && r.status !== 'Cancelled'
                            );
                            return isReg ? (
                              <span className="px-2.5 py-1 bg-green-100 text-green-700 font-semibold text-xs rounded-full inline-flex items-center gap-1">
                                Registered
                              </span>
                            ) : (
                              <button
                                onClick={() => onRegisterForEvent && onRegisterForEvent(evt.id)}
                                className="px-3 py-1 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs rounded-md shadow-xs transition-colors"
                              >
                                Register
                              </button>
                            );
                          })()}

                          {/* Vendor Service Status Selector */}
                          {user?.role === 'Vendor' && (() => {
                            const assignment = vendorAssignmentsMap[evt.id];
                            return (
                              <div className="flex items-center gap-1.5">
                                <span className="text-xs text-slate-600 font-medium">Service:</span>
                                <select
                                  aria-label="Service Status"
                                  value={assignment?.service_status || 'Assigned'}
                                  onChange={(e) => handleVendorStatusChange(assignment?.id, e.target.value, evt.id)}
                                  className="text-xs px-2 py-1 rounded border border-slate-300 bg-white font-medium text-slate-700 focus:outline-none focus:ring-1 focus:ring-blue-500"
                                >
                                  <option value="Assigned">Assigned</option>
                                  <option value="Confirmed">Confirmed</option>
                                  <option value="Completed">Completed</option>
                                </select>
                              </div>
                            );
                          })()}

                          <button
                            onClick={() => openDetails(evt)}
                            className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-md transition-colors"
                            title="View details"
                            aria-label="View details"
                          >
                            <Eye size={15} />
                          </button>
                          {!readOnly && (
                            <>
                              <button
                                onClick={() => handleOpenEdit(evt)}
                                className="p-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors"
                                title="Edit"
                                aria-label="Edit event"
                              >
                                <Edit3 size={15} />
                              </button>
                              <button
                                onClick={() => handleDelete(evt.id)}
                                className="p-1.5 bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
                                title="Delete"
                                aria-label="Delete event"
                              >
                                <Trash2 size={15} />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Showing X of Y events line & Pagination matching Image 4 */}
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
      )}

      {/* Bottom Side-by-Side Panels matching Image 4: Add Event & Edit Event */}
      {!readOnly && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          
          {/* Add Event Card */}
          {showAddForm && (
            <div id="add-event-section" className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
                <h3 className="text-lg font-bold text-[#0b1f3a]">Add Event</h3>
                <button
                  type="button"
                  aria-label="Close add event panel"
                  onClick={() => setShowAddForm(false)}
                  className="text-slate-400 hover:text-slate-600 p-1 rounded-md"
                >
                  <X size={18} />
                </button>
              </div>

              {addErrorMessage && (
                <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                  <AlertTriangle size={16} className="shrink-0" />
                  <span>{addErrorMessage}</span>
                </div>
              )}

              <form onSubmit={handleAddSubmit} className="p-6 space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 mb-1">
                      Event Name <span className="text-rose-500">*</span>
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="Enter event name"
                      value={addFormData.name}
                      onChange={(e) => setAddFormData({ ...addFormData, name: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-add-type" className="block text-sm font-semibold text-slate-700 mb-1">Event Type</label>
                    <select
                      id="evt-add-type"
                      aria-label="Event Type"
                      value={addFormData.type}
                      onChange={(e) => setAddFormData({ ...addFormData, type: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    >
                      <option value="Conference">Conference</option>
                      <option value="Workshop">Workshop</option>
                      <option value="Concert">Concert</option>
                      <option value="Corporate">Corporate</option>
                      <option value="Seminar">Seminar</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="evt-add-date" className="block text-sm font-semibold text-slate-700 mb-1">
                      Event Date <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-add-date"
                      aria-label="Event Date"
                      type="date"
                      required
                      min={today}
                      value={addFormData.date}
                      onChange={(e) => setAddFormData({ ...addFormData, date: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-add-start" className="block text-sm font-semibold text-slate-700 mb-1">
                      Start Time <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-add-start"
                      aria-label="Start Time"
                      type="time"
                      required
                      value={addFormData.start_time}
                      onChange={(e) => setAddFormData({ ...addFormData, start_time: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-add-end" className="block text-sm font-semibold text-slate-700 mb-1">
                      End Time <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-add-end"
                      aria-label="End Time"
                      type="time"
                      required
                      value={addFormData.end_time}
                      onChange={(e) => setAddFormData({ ...addFormData, end_time: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-add-attendees" className="block text-sm font-semibold text-slate-700 mb-1">
                      Expected Attendees <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-add-attendees"
                      aria-label="Expected Attendees"
                      type="number"
                      min="1"
                      required
                      placeholder="Enter expected attendees"
                      value={addFormData.expected_attendees}
                      onChange={(e) => setAddFormData({ ...addFormData, expected_attendees: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-add-budget" className="block text-sm font-semibold text-slate-700 mb-1">
                      Budget (₹) <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-add-budget"
                      aria-label="Budget in rupees"
                      type="number"
                      min="0"
                      required
                      placeholder="Enter budget"
                      value={addFormData.budget}
                      onChange={(e) => setAddFormData({ ...addFormData, budget: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-add-status" className="block text-sm font-semibold text-slate-700 mb-1">Status</label>
                    <select
                      id="evt-add-status"
                      aria-label="Status"
                      value={addFormData.status}
                      onChange={(e) => setAddFormData({ ...addFormData, status: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    >
                      <option value="Planned">Planned</option>
                      <option value="Active">Active</option>
                      <option value="Completed">Completed</option>
                      <option value="Cancelled">Cancelled</option>
                    </select>
                  </div>

                  <div className="sm:col-span-2">
                    <label htmlFor="evt-add-venue" className="block text-sm font-semibold text-slate-700 mb-1">Venue (Optional)</label>
                    <select
                      id="evt-add-venue"
                      aria-label="Venue"
                      value={addFormData.venue_id}
                      onChange={(e) => setAddFormData({ ...addFormData, venue_id: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    >
                      <option value="">-- Select Venue --</option>
                      {venues.map((v) => (
                        <option key={v.id} value={v.id} disabled={v.availability === 'Maintenance'}>
                          {v.name} ({v.location}) — Capacity: {v.capacity}{v.availability === 'Maintenance' ? ' [Maintenance]' : ''}
                        </option>
                      ))}
                    </select>
                  </div>

                  {(() => {
                    const v = venues.find((vn) => vn.id === parseInt(addFormData.venue_id, 10));
                    if (v && v.cost_per_day > addFormData.budget) {
                      return (
                        <div className="sm:col-span-2 p-3 bg-amber-50 border border-amber-200 text-amber-800 text-sm font-medium rounded-lg flex items-center gap-2">
                          <AlertTriangle size={16} className="shrink-0 text-amber-600" />
                          <span>
                            Venue cost per day (₹{v.cost_per_day.toLocaleString()}) is higher than the budget (₹{Number(addFormData.budget).toLocaleString()}).
                          </span>
                        </div>
                      );
                    }
                    return null;
                  })()}

                  <div className="sm:col-span-2">
                    <label htmlFor="add-event-description" className="block text-sm font-semibold text-slate-700 mb-1">Description</label>
                    <textarea
                      id="add-event-description"
                      aria-label="Description"
                      rows="2"
                      placeholder="Enter description (optional)..."
                      value={addFormData.description}
                      onChange={(e) => setAddFormData({ ...addFormData, description: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                    />
                  </div>
                </div>

                <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => setAddFormData(initialAddState)}
                    className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-medium transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium transition-colors shadow-xs"
                  >
                    Save Event
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* Edit Event Card */}
          {editingEventId && (
            <div id="edit-event-section" className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
                <h3 className="text-lg font-bold text-[#0b1f3a]">Edit Event</h3>
                <button
                  type="button"
                  aria-label="Close edit event panel"
                  onClick={() => setEditingEventId(null)}
                  className="text-slate-400 hover:text-slate-600 p-1 rounded-md"
                >
                  <X size={18} />
                </button>
              </div>

              {editErrorMessage && (
                <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                  <AlertTriangle size={16} className="shrink-0" />
                  <span>{editErrorMessage}</span>
                </div>
              )}

              <form onSubmit={handleEditSubmit} className="p-6 space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label htmlFor="evt-edit-name" className="block text-sm font-semibold text-slate-700 mb-1">
                      Event Name <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-edit-name"
                      aria-label="Event Name"
                      type="text"
                      required
                      value={editFormData.name}
                      onChange={(e) => setEditFormData({ ...editFormData, name: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-edit-type" className="block text-sm font-semibold text-slate-700 mb-1">Event Type</label>
                    <select
                      id="evt-edit-type"
                      aria-label="Event Type"
                      value={editFormData.type}
                      onChange={(e) => setEditFormData({ ...editFormData, type: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    >
                      <option value="Conference">Conference</option>
                      <option value="Workshop">Workshop</option>
                      <option value="Concert">Concert</option>
                      <option value="Corporate">Corporate</option>
                      <option value="Seminar">Seminar</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="evt-edit-date" className="block text-sm font-semibold text-slate-700 mb-1">
                      Event Date <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-edit-date"
                      aria-label="Event Date"
                      type="date"
                      required
                      value={editFormData.date}
                      onChange={(e) => setEditFormData({ ...editFormData, date: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-edit-start" className="block text-sm font-semibold text-slate-700 mb-1">
                      Start Time <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-edit-start"
                      aria-label="Start Time"
                      type="time"
                      required
                      value={editFormData.start_time}
                      onChange={(e) => setEditFormData({ ...editFormData, start_time: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-edit-end" className="block text-sm font-semibold text-slate-700 mb-1">
                      End Time <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-edit-end"
                      aria-label="End Time"
                      type="time"
                      required
                      value={editFormData.end_time}
                      onChange={(e) => setEditFormData({ ...editFormData, end_time: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-edit-attendees" className="block text-sm font-semibold text-slate-700 mb-1">
                      Expected Attendees <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-edit-attendees"
                      aria-label="Expected Attendees"
                      type="number"
                      min="1"
                      required
                      value={editFormData.expected_attendees}
                      onChange={(e) => setEditFormData({ ...editFormData, expected_attendees: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-edit-budget" className="block text-sm font-semibold text-slate-700 mb-1">
                      Budget (₹) <span className="text-rose-500">*</span>
                    </label>
                    <input
                      id="evt-edit-budget"
                      aria-label="Budget in rupees"
                      type="number"
                      min="0"
                      required
                      value={editFormData.budget}
                      onChange={(e) => setEditFormData({ ...editFormData, budget: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                    />
                  </div>

                  <div>
                    <label htmlFor="evt-edit-status" className="block text-sm font-semibold text-slate-700 mb-1">Status</label>
                    <select
                      id="evt-edit-status"
                      aria-label="Status"
                      value={editFormData.status}
                      onChange={(e) => setEditFormData({ ...editFormData, status: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    >
                      <option value="Planned">Planned</option>
                      <option value="Active">Active</option>
                      <option value="Completed">Completed</option>
                      <option value="Cancelled">Cancelled</option>
                    </select>
                  </div>

                  <div className="sm:col-span-2">
                    <label htmlFor="evt-edit-venue" className="block text-sm font-semibold text-slate-700 mb-1">Venue (Optional)</label>
                    <select
                      id="evt-edit-venue"
                      aria-label="Venue"
                      value={editFormData.venue_id}
                      onChange={(e) => setEditFormData({ ...editFormData, venue_id: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                    >
                      <option value="">-- Select Venue --</option>
                      {venues.map((v) => (
                        <option key={v.id} value={v.id} disabled={v.availability === 'Maintenance'}>
                          {v.name} ({v.location}) — Capacity: {v.capacity}{v.availability === 'Maintenance' ? ' [Maintenance]' : ''}
                        </option>
                      ))}
                    </select>
                  </div>

                                    {(() => {
                    const v = venues.find((vn) => vn.id === parseInt(editFormData.venue_id, 10));
                    if (v && v.cost_per_day != null && editFormData.budget != null && editFormData.budget !== '' && Number(v.cost_per_day) > Number(editFormData.budget)) {
                      return (
                        <div className="sm:col-span-2 p-3 bg-amber-50 border border-amber-200 text-amber-800 text-sm font-medium rounded-lg flex items-center gap-2">
                          <AlertTriangle size={16} className="shrink-0 text-amber-600" />
                          <span>
                            Venue cost per day (₹{Number(v.cost_per_day).toLocaleString()}) is higher than the budget (₹{Number(editFormData.budget).toLocaleString()}).
                          </span>
                        </div>
                      );
                    }
                    return null;
                  })()}

                  <div className="sm:col-span-2">
                    <label htmlFor="edit-event-description" className="block text-sm font-semibold text-slate-700 mb-1">Description</label>
                    <textarea
                      id="edit-event-description"
                      aria-label="Description"
                      rows="2"
                      value={editFormData.description}
                      onChange={(e) => setEditFormData({ ...editFormData, description: e.target.value })}
                      className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                    />
                  </div>
                </div>

                <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => setEditingEventId(null)}
                    className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-medium transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium transition-colors shadow-xs"
                  >
                    Update Event
                  </button>
                </div>
              </form>
            </div>
          )}

        </div>
      )}

      {/* Event Details Modal */}
      {detailEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="bg-white rounded-xl w-full max-w-lg border border-slate-200 shadow-xl overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <h2 className="text-xl font-bold text-[#0b1f3a]">{detailEvent.name}</h2>
              <button type="button" aria-label="Close event details" onClick={() => setDetailEvent(null)} className="text-slate-400 hover:text-slate-600">
                <X size={20} />
              </button>
            </div>
            <div className="p-6 space-y-4 text-base">
              <dl className="grid grid-cols-2 gap-x-6 gap-y-3">
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Type</dt>
                  <dd className="text-base text-slate-900 mt-0.5">{detailEvent.type}</dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Status</dt>
                  <dd className="text-base text-slate-900 mt-0.5">{detailEvent.status}</dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Date</dt>
                  <dd className="text-base text-slate-900 mt-0.5">{detailEvent.date}</dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Time</dt>
                  <dd className="text-base text-slate-900 mt-0.5">{detailEvent.start_time || '09:00'} - {detailEvent.end_time || '17:00'}</dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Venue</dt>
                  <dd className="text-base text-slate-900 mt-0.5">
                    {detailEvent.venue ? `${detailEvent.venue.name}, ${detailEvent.venue.location}` : 'Unassigned'}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Expected Attendees</dt>
                  <dd className="text-base text-slate-900 mt-0.5">
                    {detailEvent.expected_attendees}
                    {detailEvent.venue ? ` of ${detailEvent.venue.capacity} capacity` : ''}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Registrations</dt>
                  <dd className="text-base text-slate-900 font-semibold text-blue-600 mt-0.5">
                    {detailSummary ? `${detailSummary.registrations} / ${detailSummary.capacity}` : '—'}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-slate-500">Checked In</dt>
                  <dd className="text-base text-slate-900 font-semibold text-green-600 mt-0.5">
                    {detailSummary ? `${detailSummary.checked_in} attendees` : '—'}
                  </dd>
                </div>
                {user?.role !== "Attendee" && user?.role !== "Vendor" && (
                  <div>
                    <dt className="text-sm font-semibold text-slate-500">Budget</dt>
                    <dd className="text-base text-slate-900 font-mono mt-0.5">{formatINR(detailEvent.budget)}</dd>
                  </div>
                )}
                {detailEvent.venue && user?.role !== "Attendee" && user?.role !== "Vendor" && (
                  <div>
                    <dt className="text-sm font-semibold text-slate-500">Venue Cost / Day</dt>
                    <dd className="text-base text-slate-900 font-mono mt-0.5">{formatINR(detailEvent.venue.cost_per_day)}</dd>
                  </div>
                )}
              </dl>

              {/* Budget & Financials Section (Admin, Organizer) */}
              {(user?.role === 'Admin' || user?.role === 'Organizer') && (
                <div className="pt-3 border-t border-slate-100">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-sm font-bold text-slate-800">Budget & Financial Breakdown</h3>
                    {detailBudget?.utilization_percent != null && (
                      <span className="text-xs font-mono font-bold px-2 py-0.5 bg-blue-50 text-blue-700 rounded-full">
                        {detailBudget.utilization_percent}% utilized
                      </span>
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-x-4 gap-y-2 bg-slate-50 p-3.5 rounded-xl border border-slate-200/80 text-xs">
                    <div>
                      <span className="text-slate-500 font-medium">Approved Budget:</span>
                      <div className="font-bold font-mono text-slate-900 text-sm mt-0.5">
                        {formatINR(detailBudget?.total_budget ?? detailEvent.budget)}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-600 font-medium">Approved Expenses:</span>
                      <div className="font-bold font-mono text-emerald-700 text-sm mt-0.5">
                        {formatINR(detailBudget?.approved_expenses)}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-600 font-medium">Pending Requests:</span>
                      <div className="font-bold font-mono text-amber-700 text-sm mt-0.5">
                        {formatINR(detailBudget?.pending_expenses)} ({detailBudget?.pending_count || 0})
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium">Remaining Funds:</span>
                      <div className="font-bold font-mono text-purple-600 text-sm mt-0.5">
                        {formatINR(detailBudget?.remaining_budget)}
                      </div>
                    </div>
                    {(detailBudget?.sponsorship_total > 0 || detailBudget?.sponsorship_received > 0) && (
                      <div className="col-span-2 pt-2 border-t border-slate-200 flex items-center justify-between">
                        <span className="text-slate-500 font-medium">Sponsorship Total:</span>
                        <span className="font-bold font-mono text-slate-800">
                          {formatINR(detailBudget.sponsorship_total)} (Recv: {formatINR(detailBudget.sponsorship_received)})
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              )}


              {detailEvent.description && (
                <div className="pt-2 border-t border-slate-100">
                  <h3 className="text-sm font-semibold text-slate-600 mb-1">Description</h3>
                  <p className="text-base text-slate-600 leading-relaxed">{detailEvent.description}</p>
                </div>
              )}

              {/* Vendors Assigned Section */}
              <div className="pt-2 border-t border-slate-100">
                <h3 className="text-sm font-semibold text-slate-500 mb-2">Vendors Assigned</h3>
                {!detailSummary?.vendors_assigned || detailSummary.vendors_assigned.length === 0 ? (
                  <p className="text-base text-slate-400">No vendors assigned.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-base">
                      <tbody className="divide-y divide-slate-100">
                        {detailSummary.vendors_assigned.map((v, i) => (
                          <tr key={i}>
                            <td className="py-2 text-slate-800 font-medium">{v.company_name || v.name}</td>
                            <td className="py-2 text-slate-500">{v.service}</td>
                            <td className="py-2 text-slate-600 text-xs font-semibold">{v.service_status}</td>
                            <td className="py-2 text-right">
                              <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                                v.contract_status === 'Active' ? 'bg-green-100 text-green-700' :
                                v.contract_status === 'Expired' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'
                              }`}>
                                {v.contract_status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="pt-2 border-t border-slate-100">
                <h3 className="text-sm font-semibold text-slate-500 mb-2">Allocated Resources</h3>
                {detailAllocs.length === 0 ? (
                  <p className="text-base text-slate-400">No resources allocated.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-base">
                      <tbody className="divide-y divide-slate-100">
                        {detailAllocs.map((a) => (
                          <tr key={a.id}>
                            <td className="py-2 text-slate-800 font-medium">{a.resource_name}</td>
                            <td className="py-2 text-slate-500">{a.resource_type}</td>
                            <td className="py-2 text-right text-slate-800 font-semibold">{a.quantity_allocated} units</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                {!readOnly && (
                  <button
                    onClick={() => { const e = detailEvent; setDetailEvent(null); handleOpenEdit(e); }}
                    className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-base font-medium transition-colors"
                  >
                    Edit
                  </button>
                )}
                <button
                  onClick={() => setDetailEvent(null)}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-base font-medium transition-colors"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}