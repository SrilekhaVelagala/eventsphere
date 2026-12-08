import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Award, 
  Plus, 
  Pencil, 
  Trash2, 
  CheckCircle2, 
  Clock, 
  AlertTriangle, 
  Search, 
  Mail, 
  Phone, 
  DollarSign,
  Building
} from 'lucide-react';
import { apiFetch, formatINR, errText } from '../utils/api';

const API = `${API_BASE_URL}/api`;
const CATEGORIES = ['Title', 'Gold', 'Silver', 'Bronze', 'In-kind'];

export default function SponsorsView({ user }) {
  const [events, setEvents] = useState([]);
  const [selectedEventId, setSelectedEventId] = useState('all');
  const [sponsors, setSponsors] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successBanner, setSuccessBanner] = useState('');

  // Filters
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [searchTerm, setSearchTerm] = useState('');

  // Modal State
  const [showModal, setShowModal] = useState(false);
  const [editingSponsor, setEditingSponsor] = useState(null);
  const [form, setForm] = useState({
    event_id: '',
    name: '',
    amount: '',
    category: 'Gold',
    contact_person: '',
    email: '',
    phone: '',
    payment_status: 'Pledged',
  });

  // Load events
  useEffect(() => {
    const fetchEvents = async () => {
      try {
        const res = await apiFetch(`${API}/events`);
        if (res.ok) {
          const data = await res.json();
          setEvents(data || []);
          if (data.length > 0 && !form.event_id) {
            setForm((prev) => ({ ...prev, event_id: String(data[0].id) }));
          }
        }
      } catch (err) {
        setError('Failed to load events.');
      }
    };
    fetchEvents();
  }, []);

  // Load Sponsors
  const loadSponsors = async () => {
    setIsLoading(true);
    setError(null);
    try {
      let url = `${API}/sponsors`;
      const params = [];
      if (selectedEventId !== 'all') params.push(`event_id=${selectedEventId}`);
      if (categoryFilter !== 'All') params.push(`category=${categoryFilter}`);
      if (statusFilter !== 'All') params.push(`payment_status=${statusFilter}`);
      if (params.length > 0) url += `?${params.join('&')}`;

      const res = await apiFetch(url);
      if (res.ok) {
        const data = await res.json();
        setSponsors(data || []);
      } else {
        const err = await res.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to load sponsors.'));
      }
    } catch (err) {
      setError('Network error while loading sponsors.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadSponsors();
  }, [selectedEventId, categoryFilter, statusFilter]);

  // Submit / Edit Sponsor
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      alert('Sponsor name is required.');
      return;
    }
    setIsSubmitting(true);
    setError(null);
    try {
      const payload = {
        event_id: parseInt(form.event_id, 10),
        name: form.name.trim(),
        amount: parseFloat(form.amount),
        category: form.category,
        contact_person: form.contact_person ? form.contact_person.trim() : null,
        email: form.email ? form.email.trim() : null,
        phone: form.phone ? form.phone.trim() : null,
        payment_status: form.payment_status || 'Pledged',
      };

      let res;
      if (editingSponsor) {
        res = await apiFetch(`${API}/sponsors/${editingSponsor.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
      } else {
        res = await apiFetch(`${API}/sponsors`, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }

      if (res.ok) {
        setShowModal(false);
        setEditingSponsor(null);
        setSuccessBanner(editingSponsor ? 'Sponsor updated successfully!' : 'Sponsor registered successfully!');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadSponsors();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to save sponsor.'));
      }
    } catch (err) {
      setError('Error saving sponsor.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Mark as Received
  const handleMarkReceived = async (id) => {
    try {
      const res = await apiFetch(`${API}/sponsors/${id}/received`, { method: 'PUT' });
      if (res.ok) {
        setSuccessBanner('Sponsorship marked as received!');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadSponsors();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to update payment status.'));
      }
    } catch (err) {
      setError('Error updating payment status.');
    }
  };

  // Delete Sponsor
  const handleDeleteSponsor = async (id) => {
    if (!window.confirm('Are you sure you want to delete this sponsor record?')) return;
    try {
      const res = await apiFetch(`${API}/sponsors/${id}`, { method: 'DELETE' });
      if (res.ok) {
        setSuccessBanner('Sponsor deleted successfully.');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadSponsors();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to delete sponsor.'));
      }
    } catch (err) {
      setError('Error deleting sponsor.');
    }
  };

  const openAddModal = () => {
    setEditingSponsor(null);
    setForm({
      event_id: selectedEventId !== 'all' ? selectedEventId : (events.length > 0 ? String(events[0].id) : ''),
      name: '',
      amount: '',
      category: 'Gold',
      contact_person: '',
      email: '',
      phone: '',
      payment_status: 'Pledged',
    });
    setShowModal(true);
  };

  const openEditModal = (sp) => {
    setEditingSponsor(sp);
    setForm({
      event_id: String(sp.event_id),
      name: sp.name,
      amount: sp.amount,
      category: sp.category,
      contact_person: sp.contact_person || '',
      email: sp.email || '',
      phone: sp.phone || '',
      payment_status: sp.payment_status || 'Pledged',
    });
    setShowModal(true);
  };

  // Calculated Metrics
  const totalSponsorship = sponsors.reduce((sum, s) => sum + (s.amount || 0), 0);
  const receivedSponsorship = sponsors.filter((s) => s.payment_status === 'Received').reduce((sum, s) => sum + (s.amount || 0), 0);
  const pledgedSponsorship = sponsors.filter((s) => s.payment_status === 'Pledged').reduce((sum, s) => sum + (s.amount || 0), 0);

  // Filtered for client search
  const displayedSponsors = sponsors.filter((sp) => {
    if (!searchTerm) return true;
    const term = searchTerm.toLowerCase();
    return (
      sp.name.toLowerCase().includes(term) ||
      (sp.contact_person && sp.contact_person.toLowerCase().includes(term)) ||
      (sp.email && sp.email.toLowerCase().includes(term)) ||
      (sp.event_name && sp.event_name.toLowerCase().includes(term))
    );
  });

  return (
    <div className="space-y-8">
      {/* Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Sponsorship Management</h1>
          <p className="text-slate-600 text-sm mt-1">
            Track corporate partners, pledged funding, received sponsorships, and contribution tiers.
          </p>
        </div>

        <div className="flex items-center flex-wrap gap-3">
          {/* Event Filter */}
          <div className="flex items-center gap-2 bg-white px-3 py-1.5 rounded-lg border border-slate-200 shadow-2xs">
            <span className="text-xs font-semibold text-slate-600">Event:</span>
            <select
              aria-label="Filter by event"
              value={selectedEventId}
              onChange={(e) => setSelectedEventId(e.target.value)}
              className="text-sm font-bold text-slate-800 bg-transparent focus:outline-none cursor-pointer"
            >
              <option value="all">All Events</option>
              {events.map((evt) => (
                <option key={evt.id} value={evt.id}>{evt.name}</option>
              ))}
            </select>
          </div>

          <button
            onClick={openAddModal}
            className="flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-lg shadow-sm transition-all"
          >
            <Plus size={16} />
            <span>Add Sponsor</span>
          </button>
        </div>
      </div>

      {/* Success Banner */}
      {successBanner && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium rounded-lg flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={18} className="text-emerald-600" />
            <span>{successBanner}</span>
          </div>
          <button onClick={() => setSuccessBanner('')} className="text-emerald-700 font-bold text-xs">✕</button>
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

      {/* 4 Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Total Sponsorship</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Award size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">{formatINR(totalSponsorship)}</div>
          <div className="text-xs text-slate-600 mt-1">{sponsors.length} corporate partnerships</div>
        </div>

        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Funds Received</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <CheckCircle2 size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-emerald-600">{formatINR(receivedSponsorship)}</div>
          <div className="text-xs text-slate-600 mt-1">Confirmed revenue collected</div>
        </div>

        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Pledged Balance</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-amber-600">{formatINR(pledgedSponsorship)}</div>
          <div className="text-xs text-slate-600 mt-1">Pending payment settlement</div>
        </div>

        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Sponsors Count</span>
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <Building size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-purple-600">{sponsors.length}</div>
          <div className="text-xs text-slate-600 mt-1">Active contributor profiles</div>
        </div>
      </div>

      {/* Sponsors Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {/* Table Toolbar */}
        <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center flex-wrap gap-2.5">
            <div className="relative">
              <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
              <input
                aria-label="Search sponsors"
                type="text"
                placeholder="Search sponsor, contact, email..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-8 pr-3 py-1.5 bg-white border border-slate-200 rounded-lg text-xs w-56 focus:outline-none focus:border-blue-500"
              />
            </div>

            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
            >
              <option value="All">All Categories</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
            >
              <option value="All">All Statuses</option>
              <option value="Received">Received</option>
              <option value="Pledged">Pledged</option>
            </select>
          </div>

          <div className="text-xs text-slate-500 font-medium">
            Showing {displayedSponsors.length} sponsors
          </div>
        </div>

        {/* Table Content */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-xs">
                <th className="py-3 px-4">Sponsor Name</th>
                <th className="py-3 px-4">Event</th>
                <th className="py-3 px-4 text-center">Category Tier</th>
                <th className="py-3 px-4">Contact Details</th>
                <th className="py-3 px-4 text-right">Contribution Amount</th>
                <th className="py-3 px-4 text-center">Payment Status</th>
                <th className="py-3 px-4">Received Date</th>
                <th className="py-3 px-4 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    <div className="inline-flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                      <span>Loading sponsors...</span>
                    </div>
                  </td>
                </tr>
              ) : displayedSponsors.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    No sponsor records found. Click "Add Sponsor" to register one.
                  </td>
                </tr>
              ) : (
                displayedSponsors.map((sp) => (
                  <tr key={sp.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-bold text-slate-900">{sp.name}</td>
                    <td className="py-3 px-4 text-slate-700 font-medium">{sp.event_name}</td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                          sp.category === 'Title'
                            ? 'bg-purple-100 text-purple-700'
                            : sp.category === 'Gold'
                            ? 'bg-amber-100 text-amber-700'
                            : sp.category === 'Silver'
                            ? 'bg-slate-200 text-slate-700'
                            : sp.category === 'Bronze'
                            ? 'bg-orange-100 text-orange-700'
                            : 'bg-blue-100 text-blue-700'
                        }`}
                      >
                        {sp.category}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-600 space-y-0.5">
                      <div className="font-semibold text-slate-800">{sp.contact_person || '—'}</div>
                      <div className="text-[11px] text-slate-600 flex items-center gap-3">
                        {sp.email && <span className="flex items-center gap-1"><Mail size={11} /> {sp.email}</span>}
                        {sp.phone && <span className="flex items-center gap-1"><Phone size={11} /> {sp.phone}</span>}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      {formatINR(sp.amount)}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          sp.payment_status === 'Received'
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {sp.payment_status}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-600">
                      {sp.received_at ? sp.received_at.slice(0, 10) : <span className="italic text-slate-600">Pledged</span>}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <div className="flex items-center justify-center gap-1.5">
                        {sp.payment_status === 'Pledged' && (
                          <button
                            onClick={() => handleMarkReceived(sp.id)}
                            className="px-2 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 rounded text-[11px] font-medium transition-colors"
                            title="Mark as Received"
                          >
                            Mark Received
                          </button>
                        )}
                        <button
                          onClick={() => openEditModal(sp)}
                          className="p-1 text-slate-400 hover:text-blue-600 hover:bg-blue-50 rounded"
                          title="Edit"
                        >
                          <Pencil size={15} />
                        </button>
                        <button
                          onClick={() => handleDeleteSponsor(sp.id)}
                          className="p-1 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded"
                          title="Delete"
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Sponsor Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-lg w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-lg text-slate-800">
                {editingSponsor ? 'Edit Sponsor' : 'Register New Sponsor'}
              </h3>
              <button type="button" aria-label="Close dialog" onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-600 font-bold">✕</button>
            </div>
            <form onSubmit={handleSubmit} className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="sp-event-select" className="block text-xs font-semibold text-slate-600 mb-1">
                    Event *
                  </label>
                  <select
                    id="sp-event-select"
                    aria-label="Event"
                    required
                    value={form.event_id}
                    onChange={(e) => setForm({ ...form, event_id: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-medium focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  >
                    {events.map((evt) => (
                      <option key={evt.id} value={evt.id}>{evt.name}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="sp-category-select" className="block text-xs font-semibold text-slate-600 mb-1">
                    Category Tier *
                  </label>
                  <select
                    id="sp-category-select"
                    aria-label="Category Tier"
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-medium focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="sp-name-input" className="block text-xs font-semibold text-slate-600 mb-1">
                    Sponsor / Company Name *
                  </label>
                  <input
                    id="sp-name-input"
                    aria-label="Sponsor or Company Name"
                    type="text"
                    required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                    placeholder="e.g. Acme Corp"
                  />
                </div>

                <div>
                  <label htmlFor="sp-amount-input" className="block text-xs font-semibold text-slate-600 mb-1">
                    Amount (₹) *
                  </label>
                  <input
                    id="sp-amount-input"
                    aria-label="Amount"
                    type="number"
                    step="0.01"
                    min="0.01"
                    max="100000000"
                    required
                    value={form.amount}
                    onChange={(e) => setForm({ ...form, amount: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                    placeholder="e.g. 200000"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="sp-contact-input" className="block text-xs font-semibold text-slate-600 mb-1">
                  Contact Person
                </label>
                <input
                  id="sp-contact-input"
                  aria-label="Contact Person"
                  type="text"
                  value={form.contact_person}
                  onChange={(e) => setForm({ ...form, contact_person: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  placeholder="e.g. Rohan Mehta"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="sp-email-input" className="block text-xs font-semibold text-slate-600 mb-1">
                    Email
                  </label>
                  <input
                    id="sp-email-input"
                    aria-label="Email"
                    type="email"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                    placeholder="rohan@acme.com"
                  />
                </div>

                <div>
                  <label htmlFor="sp-phone-input" className="block text-xs font-semibold text-slate-600 mb-1">
                    Phone (10 digits)
                  </label>
                  <input
                    id="sp-phone-input"
                    aria-label="Phone"
                    type="tel"
                    value={form.phone}
                    onChange={(e) => setForm({ ...form, phone: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                    placeholder="9876501111"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="sp-status-select" className="block text-xs font-semibold text-slate-600 mb-1">
                  Initial Payment Status
                </label>
                <select
                  id="sp-status-select"
                  aria-label="Initial Payment Status"
                  value={form.payment_status}
                  onChange={(e) => setForm({ ...form, payment_status: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-medium focus:ring-2 focus:ring-blue-500 focus:outline-none"
                >
                  <option value="Pledged">Pledged</option>
                  <option value="Received">Received</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 text-xs font-medium rounded-lg hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg shadow-sm"
                >
                  {isSubmitting ? 'Saving...' : editingSponsor ? 'Save Changes' : 'Register Sponsor'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
