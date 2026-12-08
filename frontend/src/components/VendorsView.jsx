import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import {
  Truck,
  Plus,
  Search,
  CheckCircle,
  AlertTriangle,
  FileText,
  Calendar,
  Building,
  Mail,
  Phone,
  Clock,
  Trash2,
  Edit,
  Eye,
  Bell,
  Send,
  X,
  Layers,
  ShieldAlert,
  ArrowRight
} from 'lucide-react';
import { todayISO, getLocalDateISO } from '../utils/date';
import { apiFetch, errText } from '../utils/api';
import ContractBadge from './ContractBadge';

const API_VENDORS = `${API_BASE_URL}/api/vendors`;
const API_VENDOR_STATS = `${API_BASE_URL}/api/vendors/stats`;
const API_EVENTS = `${API_BASE_URL}/api/events`;
const API_ASSIGN = `${API_BASE_URL}/api/vendors/assign`;
const API_ASSIGNMENTS = `${API_BASE_URL}/api/vendors/assignments`;
const API_NOTIFICATIONS = `${API_BASE_URL}/api/notifications`;

const CATEGORIES = [
  'Catering',
  'Decoration',
  'Photography',
  'Sound Systems',
  'AV Equipment',
  'IT Support',
  'Security',
  'Printing',
  'Transport',
  'Beverages'
];

export default function VendorsView({ user, readOnly = false }) {
  const isVendorRole = user?.role === 'Vendor';
  const vendorIdFromUser = user?.vendor_id;

  const [vendors, setVendors] = useState([]);
  const [stats, setStats] = useState({
    total: 0,
    active: 0,
    assigned_to_events: 0,
    contracts_expiring_soon: 0
  });
  const [events, setEvents] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [notifications, setNotifications] = useState([]);

  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [selectedVendor, setSelectedVendor] = useState(null);

  // Modal State (Add / Edit)
  const [modalOpen, setModalOpen] = useState(false);
  const [editingVendorId, setEditingVendorId] = useState(null);
  const [formData, setFormData] = useState({
    company_name: '',
    contact_person: '',
    email: '',
    phone: '',
    address: '',
    service_categories: ['Catering'],
    status: user?.role === 'Admin' ? 'Active' : 'Pending',
    contract_id: '',
    contract_status: user?.role === 'Admin' ? 'Active' : 'Pending',
    contract_start: '',
    contract_end: '',
    payment_terms: 'Net 30',
    contract_terms: 'Standard Service Agreement',
    renewal_terms: 'Automatic 1-year renewal'
  });
  const [modalError, setModalError] = useState('');
  const [modalSubmitting, setModalSubmitting] = useState(false);

  // Assignment Form State
  const [assignEventId, setAssignEventId] = useState('');
  const [assignVendorId, setAssignVendorId] = useState('');
  const [assignNotes, setAssignNotes] = useState('');
  const [assignResult, setAssignResult] = useState(null); // { type: 'success' | 'error', message: '' }
  const [assignSubmitting, setAssignSubmitting] = useState(false);

  // Payment reminder message
  const [reminderStatus, setReminderStatus] = useState(null);

  // Load all initial data
  const loadInitialData = async () => {
    try {
      if (isVendorRole && vendorIdFromUser) {
        const vRes = await apiFetch(`${API_VENDORS}/${vendorIdFromUser}`);
        if (vRes.ok) {
          const vData = await vRes.json();
          setSelectedVendor(vData);
          setVendors([vData]);
        }
        return;
      }

      const [vRes, sRes, eRes, aRes] = await Promise.all([
        apiFetch(API_VENDORS),
        apiFetch(API_VENDOR_STATS).catch(() => ({ ok: false })),
        apiFetch(API_EVENTS),
        apiFetch(API_ASSIGNMENTS).catch(() => ({ ok: false }))
      ]);

      let vList = vRes.ok ? await vRes.json() : [];
      if (isVendorRole && vendorIdFromUser) {
        vList = vList.filter((v) => v.id === vendorIdFromUser);
      }
      setVendors(vList);

      if (sRes.ok) setStats(await sRes.json());
      if (eRes.ok) setEvents(await eRes.json());
      if (aRes.ok) setAssignments(await aRes.json());

      // Auto-select vendor
      if (vList.length > 0) {
        setSelectedVendor((prev) => {
          if (prev) {
            const found = vList.find((v) => v.id === prev.id);
            return found || vList[0];
          }
          return vList[0];
        });
      }
    } catch (err) {
      console.error('Failed to load vendor data:', err);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, [user]);

  // When selected vendor changes, load their notifications
  useEffect(() => {
    if (selectedVendor?.id) {
      setAssignVendorId(String(selectedVendor.id));
      apiFetch(`${API_NOTIFICATIONS}?vendor_id=${selectedVendor.id}&limit=5`)
        .then((res) => (res.ok ? res.json() : []))
        .then((data) => setNotifications(data))
        .catch((err) => console.error('Failed to load notifications:', err));
    } else {
      setNotifications([]);
    }
  }, [selectedVendor]);

  // Open Add Modal
  const handleOpenAdd = () => {
    setEditingVendorId(null);
    setFormData({
      company_name: '',
      contact_person: '',
      email: '',
      phone: '',
      address: '',
      service_categories: ['Catering'],
      status: user?.role === 'Admin' ? 'Active' : 'Pending',
      contract_id: `CON-${new Date().getFullYear()}-${Math.floor(100 + Math.random() * 900)}`,
      contract_status: user?.role === 'Admin' ? 'Active' : 'Pending',
      contract_start: todayISO(),
      contract_end: getLocalDateISO(new Date(Date.now() + 365 * 24 * 3600 * 1000)),
      payment_terms: 'Net 30',
      contract_terms: 'Standard Service Agreement',
      renewal_terms: 'Automatic 1-year renewal'
    });
    setModalError('');
    setModalOpen(true);
  };

  // Open Edit Modal
  const handleOpenEdit = (v) => {
    setEditingVendorId(v.id);
    const existingCats = v.service_category
      ? v.service_category.split(',').map((s) => s.trim()).filter(Boolean)
      : ['Catering'];
    setFormData({
      company_name: v.company_name || '',
      contact_person: v.contact_person || '',
      email: v.email || '',
      phone: v.phone || '',
      address: v.address || '',
      service_categories: existingCats,
      status: v.status || 'Active',
      contract_id: v.contract_id || '',
      contract_status: v.contract_status || 'Active',
      contract_start: v.contract_start || '',
      contract_end: v.contract_end || '',
      payment_terms: v.payment_terms || 'Net 30',
      contract_terms: v.contract_terms || 'Standard Service Agreement',
      renewal_terms: v.renewal_terms || 'Automatic 1-year renewal'
    });
    setModalError('');
    setModalOpen(true);
  };

  // Toggle Category Chip in Modal
  const handleToggleCategory = (cat) => {
    setFormData((prev) => {
      const exists = prev.service_categories.includes(cat);
      if (exists) {
        if (prev.service_categories.length === 1) return prev; // Keep at least one
        return {
          ...prev,
          service_categories: prev.service_categories.filter((c) => c !== cat)
        };
      } else {
        return {
          ...prev,
          service_categories: [...prev.service_categories, cat]
        };
      }
    });
  };

  // Submit Add / Edit
  const handleSaveVendor = async (e) => {
    e.preventDefault();
    setModalError('');

    if (!formData.company_name.trim()) {
      setModalError('Company name is required.');
      return;
    }
    if (!formData.contact_person.trim()) {
      setModalError('Contact person is required.');
      return;
    }
    if (!formData.email.trim()) {
      setModalError('Enter a valid email address.');
      return;
    }
    if (!formData.phone.trim()) {
      setModalError('Enter a valid 10-digit phone number.');
      return;
    }
    if (formData.service_categories.length === 0) {
      setModalError('Please select at least one service category.');
      return;
    }

    setModalSubmitting(true);

    const payload = {
      company_name: formData.company_name.trim(),
      contact_person: formData.contact_person.trim(),
      email: formData.email.trim().toLowerCase(),
      phone: formData.phone.trim(),
      address: formData.address.trim() || null,
      service_category: formData.service_categories.join(', '),
      status: formData.status,
      contract_id: formData.contract_id.trim() || null,
      contract_status: formData.contract_status,
      contract_start: formData.contract_start || null,
      contract_end: formData.contract_end || null,
      payment_terms: formData.payment_terms || null,
      contract_terms: formData.contract_terms || null,
      renewal_terms: formData.renewal_terms || null
    };

    try {
      const url = editingVendorId ? `${API_VENDORS}/${editingVendorId}` : API_VENDORS;
      const method = editingVendorId ? 'PUT' : 'POST';

      const res = await apiFetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await res.json().catch(() => ({}));

      if (res.ok) {
        setModalOpen(false);
        await loadInitialData();
        if (data.id) {
          setSelectedVendor(data);
        }
      } else {
        setModalError(errText(data.detail, 'Failed to save vendor.'));
      }
    } catch (err) {
      setModalError('Connection error. Could not save vendor.');
    } finally {
      setModalSubmitting(false);
    }
  };

  // Delete Vendor
  const handleDeleteVendor = async (id, e) => {
    e.stopPropagation();
    if (readOnly || isVendorRole || user?.role !== 'Admin') return;
    if (!window.confirm('Are you sure you want to delete this vendor?')) return;

    try {
      const res = await apiFetch(`${API_VENDORS}/${id}`, { method: 'DELETE' });
      if (res.status === 204) {
        if (selectedVendor?.id === id) {
          setSelectedVendor(null);
        }
        await loadInitialData();
      } else {
        const data = await res.json().catch(() => ({}));
        alert(errText(data.detail, 'Cannot delete vendor.'));
      }
    } catch (err) {
      alert('Error deleting vendor.');
    }
  };

  // Assign Vendor to Event
  const handleAssign = async (e) => {
    e.preventDefault();
    setAssignResult(null);

    const vId = parseInt(assignVendorId || selectedVendor?.id);
    const eId = parseInt(assignEventId);

    if (!eId) {
      setAssignResult({ type: 'error', message: 'Please select an event.' });
      return;
    }
    if (!vId) {
      setAssignResult({ type: 'error', message: 'Please select a vendor.' });
      return;
    }

    setAssignSubmitting(true);

    try {
      const res = await apiFetch(API_ASSIGN, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          event_id: eId,
          vendor_id: vId,
          notes: assignNotes.trim() || undefined
        })
      });

      const data = await res.json().catch(() => ({}));

      if (res.ok || res.status === 201) {
        setAssignResult({
          type: 'success',
          message: `Successfully assigned to ${data.event_name || 'event'}!`
        });
        setAssignNotes('');
        setAssignEventId('');
        // Reload assignments and notifications
        const [aRes, sRes] = await Promise.all([
          apiFetch(API_ASSIGNMENTS),
          apiFetch(API_VENDOR_STATS)
        ]);
        if (aRes.ok) setAssignments(await aRes.json());
        if (sRes.ok) setStats(await sRes.json());

        if (vId) {
          apiFetch(`${API_NOTIFICATIONS}?vendor_id=${vId}&limit=5`)
            .then((r) => (r.ok ? r.json() : []))
            .then((nData) => setNotifications(nData));
        }
      } else {
        setAssignResult({
          type: 'error',
          message: errText(data.detail, 'Failed to assign vendor.')
        });
      }
    } catch (err) {
      setAssignResult({ type: 'error', message: 'Connection error while assigning.' });
    } finally {
      setAssignSubmitting(false);
    }
  };

  // Remove Assignment
  const handleRemoveAssignment = async (assignId) => {
    if (readOnly || isVendorRole || user?.role !== 'Admin') return;
    if (!window.confirm('Remove this vendor assignment?')) return;

    try {
      const res = await apiFetch(`${API_ASSIGNMENTS}/${assignId}`, { method: 'DELETE' });
      if (res.status === 204) {
        const [aRes, sRes] = await Promise.all([
          apiFetch(API_ASSIGNMENTS),
          apiFetch(API_VENDOR_STATS)
        ]);
        if (aRes.ok) setAssignments(await aRes.json());
        if (sRes.ok) setStats(await sRes.json());
      }
    } catch (err) {
      alert('Failed to remove assignment.');
    }
  };

  // Update Assignment Status (Available to Admin, Organizer and Vendor!)
  const handleUpdateAssignmentStatus = async (assignId, newStatus) => {
    try {
      const res = await apiFetch(`${API_ASSIGNMENTS}/${assignId}/status`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ service_status: newStatus })
      });
      if (res.ok) {
        const aRes = await apiFetch(API_ASSIGNMENTS);
        if (aRes.ok) setAssignments(await aRes.json());
      }
    } catch (err) {
      alert('Failed to update service status.');
    }
  };

  // Send Payment Reminder
  const handleSendReminder = async (vendorId) => {
    if (readOnly || isVendorRole || user?.role !== 'Admin') return;
    setReminderStatus(null);
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/vendors/${vendorId}/payment-reminder`, {
        method: 'POST'
      });
      if (res.ok) {
        setReminderStatus('Payment reminder sent successfully!');
        apiFetch(`${API_NOTIFICATIONS}?vendor_id=${vendorId}&limit=5`)
          .then((r) => (r.ok ? r.json() : []))
          .then((nData) => setNotifications(nData));
        setTimeout(() => setReminderStatus(null), 4000);
      } else {
        alert('Failed to send reminder.');
      }
    } catch (err) {
      alert('Error sending payment reminder.');
    }
  };

  // Filter vendors
  const filteredVendors = vendors.filter((v) => {
    const q = searchQuery.toLowerCase().trim();
    const matchesSearch =
      !q ||
      v.company_name?.toLowerCase().includes(q) ||
      v.contact_person?.toLowerCase().includes(q) ||
      v.email?.toLowerCase().includes(q) ||
      v.service_category?.toLowerCase().includes(q);

    const matchesCat =
      !categoryFilter ||
      v.service_category?.toLowerCase().includes(categoryFilter.toLowerCase());

    return matchesSearch && matchesCat;
  });

  // Filter assignments for the selected vendor
  const selectedVendorAssignments = assignments.filter(
    (a) => a.vendor_id === selectedVendor?.id
  );

  if (isVendorRole) {
    return (
      <div className="space-y-6 max-w-5xl mx-auto">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">My Profile</h1>
          <p className="text-slate-700 text-sm mt-1">
            Company information and active contractual agreement (Read-only).
          </p>
        </div>

        {!selectedVendor ? (
          <div className="bg-white rounded-xl border border-slate-200 p-12 text-center text-slate-400">
            Loading profile...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Panel A: Vendor Details */}
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center font-bold">
                      {selectedVendor.company_name?.slice(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <h3 className="font-bold text-lg text-slate-800">
                        {selectedVendor.company_name}
                      </h3>
                      <p className="text-xs text-slate-500">Contact: {selectedVendor.contact_person}</p>
                    </div>
                  </div>
                  <span
                    className={`px-3 py-1 rounded-full text-xs font-semibold ${
                      selectedVendor.status === 'Active'
                        ? 'bg-green-100 text-green-700'
                        : 'bg-amber-100 text-amber-700'
                    }`}
                  >
                    {selectedVendor.status}
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm mb-5">
                  <div className="flex items-center gap-2 text-slate-600">
                    <Mail className="w-4 h-4 text-slate-400 shrink-0" />
                    <span className="truncate">{selectedVendor.email}</span>
                  </div>
                  <div className="flex items-center gap-2 text-slate-600">
                    <Phone className="w-4 h-4 text-slate-400 shrink-0" />
                    <span>{selectedVendor.phone}</span>
                  </div>
                  {selectedVendor.address && (
                    <div className="col-span-full flex items-center gap-2 text-slate-600">
                      <Building className="w-4 h-4 text-slate-400 shrink-0" />
                      <span>{selectedVendor.address}</span>
                    </div>
                  )}
                </div>

                <div>
                  <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                    Provided Services
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {(selectedVendor.service_category || '')
                      .split(',')
                      .map((s) => s.trim())
                      .filter(Boolean)
                      .map((cat, i) => (
                        <span
                          key={i}
                          className="px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-md text-xs font-medium"
                        >
                          {cat}
                        </span>
                      ))}
                  </div>
                </div>
              </div>

              <div className="pt-4 border-t border-slate-100 mt-6 flex items-center justify-between text-xs text-slate-500">
                <span>Assigned Events:</span>
                <span className="font-bold text-slate-700">
                  {selectedVendor.assignments?.length || 0}
                </span>
              </div>
            </div>

            {/* Panel B: Contract Information */}
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-4">
                  <div className="flex items-center gap-2">
                    <FileText className="w-5 h-5 text-blue-600" />
                    <h3 className="font-bold text-lg text-slate-800">Contract Information</h3>
                  </div>
                  <ContractBadge vendor={selectedVendor} />
                </div>

                <div className="space-y-3 text-sm">
                  <div className="flex justify-between items-center py-1 border-b border-slate-50">
                    <span className="text-slate-500">Contract ID:</span>
                    <span className="font-mono font-semibold text-slate-800">
                      {selectedVendor.contract_id || '—'}
                    </span>
                  </div>
                  <div className="flex justify-between items-center py-1 border-b border-slate-50">
                    <span className="text-slate-500">Duration:</span>
                    <span className="text-slate-800 font-medium">
                      {selectedVendor.contract_start || 'N/A'} to{' '}
                      <span
                        className={
                          selectedVendor.contract_status === 'Expired' || (selectedVendor.days_left !== null && selectedVendor.days_left < 0)
                            ? 'text-red-600 font-bold'
                            : selectedVendor.expiring_soon || (selectedVendor.days_left !== null && selectedVendor.days_left >= 0 && selectedVendor.days_left <= 30)
                            ? 'text-amber-600 font-bold'
                            : ''
                        }
                      >
                        {selectedVendor.contract_end || 'N/A'}
                      </span>
                    </span>
                  </div>
                  <div className="flex justify-between items-center py-1 border-b border-slate-50">
                    <span className="text-slate-500">Payment Terms:</span>
                    <span className="text-slate-800">{selectedVendor.payment_terms || 'Net 30'}</span>
                  </div>
                  <div className="py-1">
                    <span className="text-slate-500 block text-xs mb-1">Contract Scope & Terms:</span>
                    <p className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                      {selectedVendor.contract_terms || 'Standard Service Level Agreement'}
                    </p>
                  </div>
                  <div className="py-1">
                    <span className="text-slate-500 block text-xs mb-1">Renewal Terms:</span>
                    <p className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                      {selectedVendor.renewal_terms || 'Automatic annual renewal upon review.'}
                    </p>
                  </div>
                </div>
              </div>

              <div className="pt-4 border-t border-slate-100 mt-6 text-xs text-slate-600 text-center">
                Contract records are managed by the administration team.
              </div>
            </div>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Vendor Management</h1>
          <p className="text-slate-700 text-sm mt-1">
            Directory of service partners, contracts, event allocations and notifications.
          </p>
        </div>

        {!readOnly && !isVendorRole && (
          <button
            onClick={handleOpenAdd}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg text-sm shadow-sm transition-all flex items-center gap-2 self-start sm:self-auto"
          >
            <Plus className="w-4 h-4" /> Add Vendor
          </button>
        )}
      </div>

      {/* 4 Pastel Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Vendors */}
        <div className="bg-blue-50 border border-blue-100 rounded-xl p-4 flex items-center gap-3.5 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-blue-100 flex items-center justify-center shrink-0">
            <Truck className="w-6 h-6 text-blue-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Total Vendors
            </div>
            <div className="text-2xl font-bold text-blue-700 mt-0.5">{stats.total}</div>
          </div>
        </div>

        {/* Active Vendors */}
        <div className="bg-green-50 border border-green-100 rounded-xl p-4 flex items-center gap-3.5 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-green-100 flex items-center justify-center shrink-0">
            <CheckCircle className="w-6 h-6 text-emerald-700" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Active Vendors
            </div>
            <div className="text-2xl font-bold text-green-700 mt-0.5">{stats.active}</div>
          </div>
        </div>

        {/* Assigned to Events */}
        <div className="bg-purple-50 border border-purple-100 rounded-xl p-4 flex items-center gap-3.5 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-purple-100 flex items-center justify-center shrink-0">
            <Layers className="w-6 h-6 text-purple-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Assigned to Events
            </div>
            <div className="text-2xl font-bold text-purple-700 mt-0.5">
              {stats.assigned_to_events}
            </div>
          </div>
        </div>

        {/* Contracts Expiring Soon */}
        <div className="bg-orange-50 border border-orange-100 rounded-xl p-4 flex items-center gap-3.5 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-orange-100 flex items-center justify-center shrink-0">
            <AlertTriangle className="w-6 h-6 text-orange-600" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Expiring Soon
            </div>
            <div className="text-2xl font-bold text-orange-700 mt-0.5">
              {stats.contracts_expiring_soon ?? vendors.filter((v) => v.expiring_soon).length}
            </div>
          </div>
        </div>
      </div>

      {/* Vendor Directory Table Card */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-sm">
        {/* Table Filter Toolbar */}
        <div className="p-4 sm:p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-slate-800">Vendor Directory</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Showing {filteredVendors.length} of {vendors.length} vendors
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Category Filter */}
            <select
              aria-label="Filter vendors by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Categories</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            {/* Search */}
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Search vendor, contact, service..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-700 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 w-64"
              />
            </div>
          </div>
        </div>

        {/* Directory Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600">
                <th className="py-3 px-4">Vendor Company</th>
                <th className="py-3 px-4">Service Categories</th>
                <th className="py-3 px-4">Contact Person</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Contract</th>
                <th className="py-3 px-4">Vendor Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm text-slate-700">
              {filteredVendors.length === 0 ? (
                <tr>
                  <td colSpan="7" className="py-8 text-center text-slate-400">
                    No vendors found.
                  </td>
                </tr>
              ) : (
                filteredVendors.map((v) => {
                  const isSelected = selectedVendor?.id === v.id;
                  const catList = v.service_category
                    ? v.service_category.split(',').map((s) => s.trim())
                    : [];

                  return (
                    <tr
                      key={v.id}
                      onClick={() => setSelectedVendor(v)}
                      className={`cursor-pointer transition-colors ${
                        isSelected ? 'bg-blue-50/70' : 'hover:bg-slate-50/80'
                      }`}
                    >
                      <td className="py-3 px-4 font-semibold text-slate-800">
                        <div className="flex items-center gap-2">
                          <Building className="w-4 h-4 text-slate-400 shrink-0" />
                          <span>{v.company_name}</span>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex flex-wrap gap-1 max-w-xs">
                          {catList.map((c, i) => (
                            <span
                              key={i}
                              className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded text-xs font-medium"
                            >
                              {c}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="py-3 px-4 text-slate-700">{v.contact_person}</td>
                      <td className="py-3 px-4 text-slate-600">{v.email}</td>
                      <td className="py-3 px-4">
                        <ContractBadge vendor={v} />
                      </td>
                      <td className="py-3 px-4">
                        <span
                          className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                            v.status === 'Active'
                              ? 'bg-green-100 text-green-700'
                              : v.status === 'Pending'
                              ? 'bg-amber-100 text-amber-700'
                              : 'bg-red-100 text-red-700'
                          }`}
                        >
                          <span
                            className={`w-1.5 h-1.5 rounded-full ${
                              v.status === 'Active'
                                ? 'bg-green-600'
                                : v.status === 'Pending'
                                ? 'bg-amber-600'
                                : 'bg-red-600'
                            }`}
                          ></span>
                          {v.status || 'Active'}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5" onClick={(e) => e.stopPropagation()}>
                          {/* View details */}
                          <button
                            title="View Vendor Details"
                            onClick={() => setSelectedVendor(v)}
                            className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-md transition-colors"
                          >
                            <Eye className="w-4 h-4" />
                          </button>

                          {/* Edit button */}
                          {!readOnly && !isVendorRole && (
                            <button
                              title="Edit Vendor"
                              onClick={() => handleOpenEdit(v)}
                              className="p-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors"
                            >
                              <Edit className="w-4 h-4" />
                            </button>
                          )}

                          {/* Delete button (Admin only) */}
                          {user?.role === 'Admin' && (
                            <button
                              title="Delete Vendor"
                              onClick={(e) => handleDeleteVendor(v.id, e)}
                              className="p-1.5 bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
                            >
                              <Trash2 className="w-4 h-4" />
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
      </div>

      {/* Four Detailed Panels Below the Table */}
      {selectedVendor ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Panel A: Vendor Details */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-4">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center font-bold">
                    {selectedVendor.company_name?.slice(0, 2).toUpperCase()}
                  </div>
                  <div>
                    <h3 className="font-bold text-lg text-slate-800">
                      {selectedVendor.company_name}
                    </h3>
                    <p className="text-xs text-slate-500">Contact: {selectedVendor.contact_person}</p>
                  </div>
                </div>
                <span
                  className={`px-3 py-1 rounded-full text-xs font-semibold ${
                    selectedVendor.status === 'Active'
                      ? 'bg-green-100 text-green-700'
                      : 'bg-amber-100 text-amber-700'
                  }`}
                >
                  {selectedVendor.status}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm mb-5">
                <div className="flex items-center gap-2 text-slate-600">
                  <Mail className="w-4 h-4 text-slate-400 shrink-0" />
                  <span className="truncate">{selectedVendor.email}</span>
                </div>
                <div className="flex items-center gap-2 text-slate-600">
                  <Phone className="w-4 h-4 text-slate-400 shrink-0" />
                  <span>{selectedVendor.phone}</span>
                </div>
                {selectedVendor.address && (
                  <div className="col-span-full flex items-center gap-2 text-slate-600">
                    <Building className="w-4 h-4 text-slate-400 shrink-0" />
                    <span>{selectedVendor.address}</span>
                  </div>
                )}
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                  Provided Services
                </h4>
                <div className="flex flex-wrap gap-1.5">
                  {(selectedVendor.service_category || '')
                    .split(',')
                    .map((s) => s.trim())
                    .filter(Boolean)
                    .map((cat, i) => (
                      <span
                        key={i}
                        className="px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-md text-xs font-medium"
                      >
                        {cat}
                      </span>
                    ))}
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 mt-6 flex items-center justify-between text-xs text-slate-500">
              <span>Total Event Assignments:</span>
              <span className="font-bold text-slate-700">{selectedVendorAssignments.length}</span>
            </div>
          </div>

          {/* Panel B: Contract Information */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-4">
                <div className="flex items-center gap-2">
                  <FileText className="w-5 h-5 text-blue-600" />
                  <h3 className="font-bold text-lg text-slate-800">Contract Information</h3>
                </div>
                <ContractBadge vendor={selectedVendor} />
              </div>

              <div className="space-y-3 text-sm">
                <div className="flex justify-between items-center py-1 border-b border-slate-50">
                  <span className="text-slate-500">Contract ID:</span>
                  <span className="font-mono font-semibold text-slate-800">
                    {selectedVendor.contract_id || '—'}
                  </span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-slate-50">
                  <span className="text-slate-500">Duration:</span>
                  <span className="text-slate-800 font-medium">
                    {selectedVendor.contract_start || 'N/A'} to{' '}
                    <span
                      className={
                        selectedVendor.contract_status === 'Expired' || (selectedVendor.days_left !== null && selectedVendor.days_left < 0)
                          ? 'text-red-600 font-bold'
                          : selectedVendor.expiring_soon || (selectedVendor.days_left !== null && selectedVendor.days_left >= 0 && selectedVendor.days_left <= 30)
                          ? 'text-amber-600 font-bold'
                          : ''
                      }
                    >
                      {selectedVendor.contract_end || 'N/A'}
                    </span>
                  </span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-slate-50">
                  <span className="text-slate-500">Payment Terms:</span>
                  <span className="text-slate-800">{selectedVendor.payment_terms || 'Net 30'}</span>
                </div>
                <div className="py-1">
                  <span className="text-slate-500 block text-xs mb-1">Contract Scope & Terms:</span>
                  <p className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                    {selectedVendor.contract_terms || 'Standard Service Level Agreement'}
                  </p>
                </div>
                <div className="py-1">
                  <span className="text-slate-500 block text-xs mb-1">Renewal Terms:</span>
                  <p className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                    {selectedVendor.renewal_terms || 'Renewal subject to performance review.'}
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Panel C: Vendor Assignment to Event */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Calendar className="w-5 h-5 text-blue-600" />
                <h3 className="font-bold text-lg text-slate-800">Event Allocations</h3>
              </div>
              <span className="text-xs text-slate-500 font-medium">
                For: <span className="text-slate-800 font-semibold">{selectedVendor.company_name}</span>
              </span>
            </div>

            {/* Assign Form (Admin/Organizer only) */}
            {!readOnly && !isVendorRole && (
              <form onSubmit={handleAssign} className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Assign to New Event
                </h4>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-semibold text-slate-600 mb-1 block">
                      Target Event *
                    </label>
                    <select
                      aria-label="Target Event for vendor assignment"
                      value={assignEventId}
                      onChange={(e) => setAssignEventId(e.target.value)}
                      className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    >
                      <option value="">Select Event...</option>
                      {events.map((ev) => (
                        <option key={ev.id} value={ev.id}>
                          {ev.name} ({ev.date})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="text-xs font-semibold text-slate-600 mb-1 block">
                      Vendor *
                    </label>
                    <select
                      aria-label="Vendor to assign"
                      value={assignVendorId}
                      onChange={(e) => setAssignVendorId(e.target.value)}
                      className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    >
                      {vendors.map((vn) => (
                        <option key={vn.id} value={vn.id}>
                          {vn.company_name} ({vn.service_category})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label className="text-xs font-semibold text-slate-600 mb-1 block">Notes</label>
                  <input
                    type="text"
                    placeholder="e.g. VIP lunch service, set up 2 hours before start"
                    value={assignNotes}
                    onChange={(e) => setAssignNotes(e.target.value)}
                    className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>

                <div className="flex items-center justify-between pt-1">
                  <button
                    type="submit"
                    disabled={assignSubmitting}
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium text-sm rounded-lg shadow-sm transition-all flex items-center gap-2"
                  >
                    Assign Vendor
                  </button>
                </div>

                {/* Result Message Panel */}
                {assignResult?.type === 'success' && (
                  <div className="p-3 bg-green-50 border border-green-200 text-green-800 rounded-lg text-xs font-medium flex items-center gap-2">
                    <CheckCircle className="w-4 h-4 text-emerald-700 shrink-0" />
                    <span>{assignResult.message}</span>
                  </div>
                )}
                {assignResult?.type === 'error' && (
                  <div className="p-3 bg-red-50 border border-red-200 text-red-800 rounded-lg text-xs font-medium flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
                    <span>{assignResult.message}</span>
                  </div>
                )}
              </form>
            )}

            {/* List of current assignments for selected vendor */}
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                Active Assignments ({selectedVendorAssignments.length})
              </h4>

              {selectedVendorAssignments.length === 0 ? (
                <p className="text-sm text-slate-400 py-4 text-center bg-slate-50 rounded-lg border border-dashed border-slate-200">
                  No event assignments for this vendor yet.
                </p>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {selectedVendorAssignments.map((as) => (
                    <div
                      key={as.id}
                      className="p-3 bg-white border border-slate-200 rounded-lg shadow-2xs flex items-center justify-between gap-3 text-sm"
                    >
                      <div>
                        <div className="font-semibold text-slate-800">{as.event_name}</div>
                        <div className="text-xs text-slate-500 flex items-center gap-2 mt-0.5">
                          <span>{as.date}</span>
                          {as.start_time && (
                            <span>
                              {as.start_time} - {as.end_time}
                            </span>
                          )}
                          <span>• {as.venue}</span>
                        </div>
                        {as.notes && (
                          <div className="text-xs text-slate-600 italic mt-1 bg-slate-50 px-2 py-0.5 rounded">
                            "{as.notes}"
                          </div>
                        )}
                      </div>

                      <div className="flex items-center gap-2 shrink-0">
                        {/* Service Status Select (Vendor role can update too!) */}
                        <select
                          aria-label="Service Status"
                          value={as.service_status || 'Assigned'}
                          onChange={(e) => handleUpdateAssignmentStatus(as.id, e.target.value)}
                          className="px-2 py-1 bg-slate-50 border border-slate-300 rounded text-xs font-medium text-slate-700 focus:outline-none focus:ring-1 focus:ring-blue-500"
                        >
                          <option value="Assigned">Assigned</option>
                          <option value="In Progress">In Progress</option>
                          <option value="Completed">Completed</option>
                          <option value="Cancelled">Cancelled</option>
                        </select>

                        {/* Remove button */}
                        {!readOnly && !isVendorRole && (
                          <button
                            title="Remove Assignment"
                            onClick={() => handleRemoveAssignment(as.id)}
                            className="p-1 text-slate-400 hover:text-red-600 transition-colors"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Panel D: Notifications */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-4">
                <div className="flex items-center gap-2">
                  <Bell className="w-5 h-5 text-blue-600" />
                  <h3 className="font-bold text-lg text-slate-800">Notifications</h3>
                </div>
                {!readOnly && !isVendorRole && (
                  <button
                    onClick={() => handleSendReminder(selectedVendor.id)}
                    className="px-3 py-1.5 bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5"
                  >
                    <Send className="w-3.5 h-3.5" />
                    Send Payment Reminder
                  </button>
                )}
              </div>

              {reminderStatus && (
                <div className="p-3 mb-3 bg-green-50 border border-green-200 text-green-800 rounded-lg text-xs font-medium flex items-center gap-2 animate-fadeIn">
                  <CheckCircle className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>{reminderStatus}</span>
                </div>
              )}

              {/* Notification Items */}
              {notifications.length === 0 ? (
                <p className="text-sm text-slate-400 py-8 text-center bg-slate-50 rounded-lg border border-dashed border-slate-200">
                  No notifications recorded for this vendor.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {notifications.map((n) => (
                    <div
                      key={n.id}
                      className="p-3 bg-slate-50/70 border border-slate-200 rounded-lg text-sm flex items-start gap-2.5"
                    >
                      <div className="w-2 h-2 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                            {n.type}
                          </span>
                          <span className="text-[11px] text-slate-400 font-mono">
                            {n.created_at}
                          </span>
                        </div>
                        <p className="text-xs text-slate-600 mt-1">{n.message}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="pt-4 border-t border-slate-100 mt-4 text-xs text-slate-600 flex items-center justify-between">
              <span>Showing last 5 alerts</span>
              <span className="font-medium text-slate-600">{selectedVendor.company_name}</span>
            </div>
          </div>
        </div>
      ) : (
        <div className="p-8 text-center bg-white rounded-xl border border-slate-200 text-slate-500 shadow-sm">
          Select a vendor above to inspect details, contract terms, event assignments and notifications.
        </div>
      )}

      {/* Add / Edit Vendor Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-xs">
          <div className="bg-white rounded-xl shadow-xl border border-slate-200 max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 animate-scaleUp">
            <div className="flex items-center justify-between pb-4 border-b border-slate-200 mb-5">
              <div>
                <h3 className="text-lg font-bold text-slate-800">
                  {editingVendorId ? 'Edit Vendor' : 'Add New Vendor'}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Configure partner profile, contact credentials and contract specifications.
                </p>
              </div>
              <button
                type="button"
                aria-label="Close dialog"
                onClick={() => setModalOpen(false)}
                className="p-1 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="p-3 mb-4 bg-red-50 border border-red-200 text-red-800 text-xs font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleSaveVendor} className="space-y-4">
              {/* Company & Contact */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="vn-company-input" className="block text-xs font-semibold text-slate-700 mb-1">
                    Company Name *
                  </label>
                  <input
                    id="vn-company-input"
                    aria-label="Company Name"
                    type="text"
                    required
                    value={formData.company_name}
                    onChange={(e) => setFormData({ ...formData, company_name: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label htmlFor="vn-contact-input" className="block text-xs font-semibold text-slate-700 mb-1">
                    Contact Person *
                  </label>
                  <input
                    id="vn-contact-input"
                    aria-label="Contact Person"
                    type="text"
                    required
                    value={formData.contact_person}
                    onChange={(e) => setFormData({ ...formData, contact_person: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
              </div>

              {/* Email & Phone */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="vn-email-input" className="block text-xs font-semibold text-slate-700 mb-1">
                    Email Address *
                  </label>
                  <input
                    id="vn-email-input"
                    aria-label="Email Address"
                    type="email"
                    required
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label htmlFor="vn-phone-input" className="block text-xs font-semibold text-slate-700 mb-1">
                    Phone Number (10 Digits) *
                  </label>
                  <input
                    id="vn-phone-input"
                    aria-label="Phone Number"
                    type="text"
                    required
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
              </div>

              {/* Address & Vendor Status */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="sm:col-span-2">
                  <label htmlFor="vn-address-input" className="block text-xs font-semibold text-slate-700 mb-1">Address</label>
                  <input
                    id="vn-address-input"
                    aria-label="Address"
                    type="text"
                    value={formData.address}
                    onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Status</label>
                  {user?.role === 'Admin' ? (
                    <select
                      aria-label="Vendor Status"
                      value={formData.status}
                      onChange={(e) => setFormData({ ...formData, status: e.target.value })}
                      className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    >
                      <option value="Active">Active</option>
                      <option value="Pending">Pending</option>
                      <option value="Suspended">Suspended</option>
                    </select>
                  ) : (
                    <div className="px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800">
                      <span className="font-medium">{formData.status || 'Pending'}</span>
                      <p className="text-[11px] text-slate-400 mt-0.5">Only Admin can change status</p>
                    </div>
                  )}
                </div>
              </div>

              {/* Service Categories Multi-select Chips */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Service Category * (Select all that apply)
                </label>
                <div className="flex flex-wrap gap-2 p-3 bg-slate-50 border border-slate-200 rounded-lg">
                  {CATEGORIES.map((cat) => {
                    const selected = formData.service_categories.includes(cat);
                    return (
                      <button
                        type="button"
                        key={cat}
                        onClick={() => handleToggleCategory(cat)}
                        className={`px-3 py-1 rounded-full text-xs font-medium transition-all ${
                          selected
                            ? 'bg-blue-600 text-white shadow-xs'
                            : 'bg-white text-slate-700 border border-slate-300 hover:bg-slate-100'
                        }`}
                      >
                        {cat}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Contract Information Header */}
              <div className="pt-2 border-t border-slate-200">
                <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                  Contract Terms & Validity
                </h4>
              </div>

              {/* Contract ID & Contract Status */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Contract ID
                  </label>
                  <input
                    aria-label="Contract ID"
                    type="text"
                    value={formData.contract_id}
                    onChange={(e) => setFormData({ ...formData, contract_id: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Contract Status
                  </label>
                  <select
                    aria-label="Contract Status"
                    value={formData.contract_status}
                    onChange={(e) => setFormData({ ...formData, contract_status: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="Active">Active</option>
                    <option value="Expiring Soon">Expiring Soon</option>
                    <option value="Expired">Expired</option>
                    <option value="Pending">Pending</option>
                    <option value="None">None</option>
                  </select>
                </div>
              </div>

              {/* Dates */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="vn-start-input" className="block text-xs font-semibold text-slate-700 mb-1">
                    Start Date
                  </label>
                  <input
                    id="vn-start-input"
                    aria-label="Contract Start Date"
                    type="date"
                    value={formData.contract_start}
                    onChange={(e) => setFormData({ ...formData, contract_start: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label htmlFor="vn-end-input" className="block text-xs font-semibold text-slate-700 mb-1">
                    End Date
                  </label>
                  <input
                    id="vn-end-input"
                    aria-label="Contract End Date"
                    type="date"
                    value={formData.contract_end}
                    onChange={(e) => setFormData({ ...formData, contract_end: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
              </div>

              {/* Payment & Terms */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label htmlFor="vn-pay-terms" className="block text-xs font-semibold text-slate-700 mb-1">
                    Payment Terms
                  </label>
                  <input
                    id="vn-pay-terms"
                    aria-label="Payment Terms"
                    type="text"
                    value={formData.payment_terms}
                    onChange={(e) => setFormData({ ...formData, payment_terms: e.target.value })}
                    placeholder="e.g. Net 30, 50% upfront"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label htmlFor="vn-contract-terms" className="block text-xs font-semibold text-slate-700 mb-1">
                    Contract Terms
                  </label>
                  <input
                    id="vn-contract-terms"
                    aria-label="Contract Terms"
                    type="text"
                    value={formData.contract_terms}
                    onChange={(e) => setFormData({ ...formData, contract_terms: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                <div>
                  <label htmlFor="vn-renewal-terms" className="block text-xs font-semibold text-slate-700 mb-1">
                    Renewal Terms
                  </label>
                  <input
                    id="vn-renewal-terms"
                    aria-label="Renewal Terms"
                    type="text"
                    value={formData.renewal_terms}
                    onChange={(e) => setFormData({ ...formData, renewal_terms: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
              </div>

              {/* Modal Buttons */}
              <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 rounded-lg text-sm font-medium hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={modalSubmitting}
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg text-sm font-medium shadow-sm transition-all"
                >
                  {modalSubmitting ? 'Saving...' : editingVendorId ? 'Save Changes' : 'Create Vendor'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
