import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Plus, Edit3, Trash2, Search, AlertTriangle, Calendar, MapPin, Users, X,
  ChevronLeft, ChevronRight, CheckCircle2, Clock
} from 'lucide-react';
import { todayISO, getLocalDateISO } from '../utils/date';
import { apiFetch, errText } from '../utils/api';

const API_VENUES = `${API_BASE_URL}/api/venues`;
const API_VENUE_AVAILABILITY = `${API_BASE_URL}/api/venues/availability`;



export default function VenueManagement({ readOnly = false, user }) {
  const [venues, setVenues] = useState([]);
  const [selectedDate, setSelectedDate] = useState(todayISO());
  const [availabilityMap, setAvailabilityMap] = useState({});
  const [searchTerm, setSearchTerm] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Form states matching Image 5
  const [showAddForm, setShowAddForm] = useState(true);
  const [editingVenueId, setEditingVenueId] = useState(null);
  const [formErrorMessage, setFormErrorMessage] = useState('');

  const initialFormState = {
    name: '',
    location: '',
    capacity: 250,
    cost_per_day: 15000,
    availability: 'Available',
    description: '',
  };
  const [formData, setFormData] = useState(initialFormState);

  const fetchVenues = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await apiFetch(API_VENUES);
      if (res.ok) {
        setVenues(await res.json());
      } else {
        throw new Error('Failed to fetch venues');
      }
    } catch (err) {
      console.error('Failed to load venues:', err);
      setError('Failed to load data. Check that the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  const fetchAvailability = async (date) => {
    try {
      const res = await apiFetch(`${API_VENUE_AVAILABILITY}?date=${date}`);
      if (res.ok) {
        const data = await res.json();
        const map = {};
        data.forEach((item) => {
          map[item.venue_id] = item;
        });
        setAvailabilityMap(map);
      }
    } catch (err) {
      console.error('Failed to load venue availability for date:', err);
    }
  };

  useEffect(() => {
    fetchVenues();
  }, []);

  useEffect(() => {
    if (selectedDate) {
      fetchAvailability(selectedDate);
    }
  }, [selectedDate]);

  const getVenueStatus = (v) => {
    if (v.availability === 'Maintenance') return 'Maintenance';
    const info = availabilityMap[v.id];
    if (info) {
      if (info.status === 'Maintenance') return 'Maintenance';
      if (info.status === 'Booked' || (info.bookings && info.bookings.length > 0)) return 'Booked';
      return 'Free';
    }
    return 'Free';
  };

  // Summary Metrics matching Image 5
  const totalVenues = venues.length;
  const availableVenues = venues.filter((v) => getVenueStatus(v) === 'Free').length;
  const bookedVenues = venues.filter((v) => getVenueStatus(v) === 'Booked').length;
  const totalCapacity = venues.reduce((sum, v) => sum + (v.capacity || 0), 0);

  const summaryStats = [
    { label: 'Total Venues', value: totalVenues, icon: MapPin, bg: 'bg-blue-50', iconBg: 'bg-blue-100 text-blue-600', numColor: 'text-blue-600' },
    { label: 'Available Venues', value: availableVenues, icon: CheckCircle2, bg: 'bg-green-50', iconBg: 'bg-green-100 text-emerald-700', numColor: 'text-emerald-700' },
    { label: 'Booked Venues', value: bookedVenues, icon: Calendar, bg: 'bg-red-50', iconBg: 'bg-red-100 text-red-600', numColor: 'text-red-600' },
    { label: 'Total Capacity', value: (totalCapacity || 0).toLocaleString(), icon: Users, bg: 'bg-purple-50', iconBg: 'bg-purple-100 text-purple-600', numColor: 'text-purple-600' },
  ];

  const handleOpenAdd = () => {
    setEditingVenueId(null);
    setFormData(initialFormState);
    setFormErrorMessage('');
    setShowAddForm(true);
    const formEl = document.getElementById('venue-form-section');
    if (formEl) formEl.scrollIntoView({ behavior: 'smooth' });
  };

  const handleOpenEdit = (v) => {
    setEditingVenueId(v.id);
    setFormData({
      name: v.name,
      location: v.location,
      capacity: v.capacity,
      cost_per_day: v.cost_per_day,
      availability: v.availability,
      description: v.description || '',
    });
    setFormErrorMessage('');
    setShowAddForm(true);
    const formEl = document.getElementById('venue-form-section');
    if (formEl) formEl.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormErrorMessage('');

    const capacity = parseInt(formData.capacity, 10);
    const cost = parseFloat(formData.cost_per_day);

    if (isNaN(capacity) || capacity < 1) {
      setFormErrorMessage('Please enter a valid venue capacity (at least 1).');
      return;
    }
    if (isNaN(cost) || cost < 0) {
      setFormErrorMessage('Please enter a valid cost per day (0 or more).');
      return;
    }

    const payload = {
      ...formData,
      capacity: capacity,
      cost_per_day: cost,
    };

    const isEdit = editingVenueId !== null;
    const url = isEdit ? `${API_VENUES}/${editingVenueId}` : API_VENUES;
    const method = isEdit ? 'PUT' : 'POST';

    try {
      const res = await apiFetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const err = await res.json();
        setFormErrorMessage(errText(err.detail, 'Failed to save venue'));
        return;
      }

      setFormData(initialFormState);
      setEditingVenueId(null);
      fetchVenues();
      if (selectedDate) fetchAvailability(selectedDate);
    } catch (err) {
      setFormErrorMessage('Failed to connect to backend server');
    }
  };

  const handleDelete = async (id) => {
    if (user?.role !== 'Admin') return;
    if (!window.confirm('Are you sure you want to remove this venue?')) return;
    try {
      const res = await apiFetch(`${API_VENUES}/${id}`, { method: 'DELETE' });
      if (!res.ok) {
        const errorData = await res.json();
        setError(errText(errorData.detail, 'Failed to delete venue'));
        return;
      }
      if (editingVenueId === id) {
        setEditingVenueId(null);
        setFormData(initialFormState);
      }
      fetchVenues();
      if (selectedDate) fetchAvailability(selectedDate);
    } catch (err) {
      setError('Failed to load data. Check that the backend is running.');
    }
  };

  const filteredVenues = venues.filter((v) =>
    v.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    v.location.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const getStatusBadge = (status) => {
    switch (status) {
      case 'Available':
      case 'Free':
        return 'bg-green-100 text-green-700';
      case 'Booked':
        return 'bg-red-100 text-red-700';
      case 'Maintenance':
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-10">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Venue Management</h1>
        <p className="text-base text-slate-700 mt-1">Manage event venues and their availability.</p>
      </div>

      {/* Summary Cards matching Image 5 */}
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

      {/* Date picker for checking dynamic date availability */}
      <div className="p-3.5 bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm">
        <div className="flex items-center gap-2.5">
          <Calendar className="text-blue-600 shrink-0" size={18} />
          <span className="font-semibold text-slate-700">Check availability for date:</span>
          <input
            aria-label="Filter venues by date"
            type="date"
            value={selectedDate}
            onChange={(e) => setSelectedDate(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 text-slate-800 font-medium focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>
        <span className="text-xs text-slate-500">
          Showing schedule for <strong className="text-slate-700">{selectedDate}</strong>
        </span>
      </div>

      {/* Error banner */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-xl flex items-center gap-2">
          <AlertTriangle size={18} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {isLoading ? (
        <div className="p-12 text-center text-slate-400 font-medium text-base">Loading venues...</div>
      ) : (
        /* Venue List Table Card matching Image 5 */
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 border-b border-slate-100 bg-slate-50/40">
            <h2 className="text-xl font-bold text-[#0b1f3a]">Venue List</h2>

            <div className="flex items-center gap-3">
              <div className="relative w-64 max-w-xs">
                <Search className="absolute left-3.5 top-3 text-slate-400" size={17} />
                <input
                  aria-label="Search venues by name or location"
                  type="text"
                  placeholder="Search by name or location..."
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
                  <span>Add Venue</span>
                </button>
              )}
            </div>
          </div>

          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Venues list table">
            <table className="w-full text-left text-base">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-sm">
                  <th className="py-3 px-4 w-12">#</th>
                  <th className="py-3 px-4">Venue Name</th>
                  <th className="py-3 px-4">Location</th>
                  <th className="py-3 px-4">Capacity</th>
                  {!readOnly && <th className="py-3 px-4">Cost Per Day (₹)</th>}
                  <th className="py-3 px-4">Availability</th>
                  {!readOnly && <th className="py-3 px-4 text-center">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredVenues.length === 0 ? (
                  <tr>
                    <td colSpan={readOnly ? 5 : 7} className="py-12 text-center text-slate-400 text-base">
                      No venues found matching your criteria.
                    </td>
                  </tr>
                ) : (
                  filteredVenues.map((v, idx) => {
                    const info = availabilityMap[v.id];
                    const dateStatus = info ? info.status : (v.availability === 'Maintenance' ? 'Maintenance' : 'Free');
                    return (
                      <tr key={v.id} className="hover:bg-slate-50 transition-colors">
                        <td className="py-3 px-4 text-base text-slate-400 font-mono">{idx + 1}</td>
                        <td className="py-3 px-4 font-semibold text-slate-900 text-base">
                          {v.name}
                          {v.description && (
                            <span className="block text-xs text-slate-600 font-normal">{v.description}</span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-slate-600 text-base">{v.location}</td>
                        <td className="py-3 px-4 text-slate-700 text-base font-semibold">{v.capacity}</td>
                        {!readOnly && (
                          <td className="py-3 px-4 text-slate-800 text-base font-mono">
                            {v.cost_per_day != null ? (v.cost_per_day.toLocaleString ? v.cost_per_day.toLocaleString() : v.cost_per_day) : '—'}
                          </td>
                        )}
                        <td className="py-3 px-4">
                          {dateStatus === 'Free' && (
                            <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold bg-green-100 text-green-700">
                              Free
                            </span>
                          )}
                          {dateStatus === 'Maintenance' && (
                            <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700">
                              Maintenance
                            </span>
                          )}
                          {dateStatus === 'Booked' && (
                            <div>
                              <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-700">
                                Booked
                              </span>
                              {info?.bookings?.map((b, bIdx) => (
                                <span key={b.event_id || bIdx} className="block text-xs text-slate-500 mt-0.5 leading-tight">
                                  {b.event_name || b.name} {b.start_time && b.end_time ? `${b.start_time}-${b.end_time}` : ''}
                                </span>
                              ))}
                            </div>
                          )}
                        </td>
                        {!readOnly && (
                          <td className="py-3 px-4 text-center">
                            <div className="inline-flex items-center justify-center gap-1.5">
                              <button
                                onClick={() => handleOpenEdit(v)}
                                className="p-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors"
                                title="Edit"
                              >
                                <Edit3 size={15} />
                              </button>
                              {(user?.role === 'Admin') && (
                                <button
                                  onClick={() => handleDelete(v.id)}
                                  className="p-1.5 bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
                                  title="Delete"
                                >
                                  <Trash2 size={15} />
                                </button>
                              )}
                            </div>
                          </td>
                        )}
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Showing X of Y venues line & Pagination matching Image 5 */}
          <div className="px-6 py-3.5 border-t border-slate-100 flex items-center justify-between text-sm text-slate-500 bg-slate-50/30">
            <span>Showing 1 to {filteredVenues.length} of {venues.length} venues</span>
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

      {/* Add / Edit Venue Form */}
      {!readOnly && (
        <div id="venue-form-section" className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden max-w-4xl">
          <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <h3 className="text-lg font-bold text-[#0b1f3a]">
              {editingVenueId ? 'Edit Venue' : 'Add Venue'}
            </h3>
            <button
              type="button"
              aria-label="Close venue form"
              onClick={() => { setEditingVenueId(null); setFormData(initialFormState); }}
              className="text-slate-400 hover:text-slate-600 p-1 rounded-md"
            >
              <X size={18} />
            </button>
          </div>

          {formErrorMessage && (
            <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
              <AlertTriangle size={16} className="shrink-0" />
              <span>{formErrorMessage}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="p-6 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Venue Name <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  placeholder="Enter venue name"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                />
              </div>

              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Location <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  placeholder="Enter location"
                  value={formData.location}
                  onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                  className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                />
              </div>

              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Capacity <span className="text-rose-500">*</span>
                </label>
                <input
                  type="number"
                  min="1"
                  required
                  placeholder="Enter capacity"
                  value={formData.capacity}
                  onChange={(e) => setFormData({ ...formData, capacity: e.target.value })}
                  className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                />
              </div>

              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Cost Per Day (₹) <span className="text-rose-500">*</span>
                </label>
                <input
                  type="number"
                  min="0"
                  required
                  placeholder="Enter cost per day"
                  value={formData.cost_per_day}
                  onChange={(e) => setFormData({ ...formData, cost_per_day: e.target.value })}
                  className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Venue Status <span className="text-rose-500">*</span>
                </label>
                <select
                  aria-label="Availability Status"
                  value={formData.availability}
                  onChange={(e) => setFormData({ ...formData, availability: e.target.value })}
                  className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                >
                  <option value="Available">Available</option>
                  <option value="Maintenance">Under Maintenance</option>
                </select>
                <p className="text-xs text-slate-500 mt-1">
                  Bookings are checked by date and time. Use Under Maintenance only to take a venue out of service.
                </p>
              </div>

              <div className="sm:col-span-2">
                <label className="block text-sm font-semibold text-slate-700 mb-1">Description</label>
                <textarea
                  rows="3"
                  placeholder="Enter venue description (optional)..."
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => { setEditingVenueId(null); setFormData(initialFormState); }}
                className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-medium transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium transition-colors shadow-xs"
              >
                {editingVenueId ? 'Update Venue' : 'Save Venue'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}