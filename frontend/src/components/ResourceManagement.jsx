import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { apiFetch, errText } from '../utils/api';
import { 
  Plus, Edit3, Trash2, Box, CheckCircle2, 
  AlertTriangle, Search, X, Users, Clock,
  ChevronLeft, ChevronRight, ShieldCheck, ArrowRight
} from 'lucide-react';

const API_RESOURCES = `${API_BASE_URL}/api/resources`;
const API_EVENTS = `${API_BASE_URL}/api/events`;
const API_ALLOCATIONS = `${API_BASE_URL}/api/allocations`;
const API_CHECK_RESOURCE = `${API_BASE_URL}/api/check-resource`;



export default function ResourceManagement({ readOnly = false, user }) {
  const [resources, setResources] = useState([]);
  const [events, setEvents] = useState([]);
  const [allocations, setAllocations] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Form states matching Image 1
  const [editingResourceId, setEditingResourceId] = useState(null);
  const [resourceFormData, setResourceFormData] = useState({
    name: '',
    type: 'AV Equipment',
    total_quantity: 10,
    status: 'Available',
    description: '',
  });
  const [formError, setFormError] = useState('');

  // Allocation Form State
  const [selectedEventId, setSelectedEventId] = useState('');
  const [selectedResourceId, setSelectedResourceId] = useState('');
  const [allocateQty, setAllocateQty] = useState(1);
  const [allocError, setAllocError] = useState('');
  const [allocSuccess, setAllocSuccess] = useState('');
  const [isCheckingResource, setIsCheckingResource] = useState(false);

  const loadData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [resRes, evRes, alRes] = await Promise.all([
        apiFetch(API_RESOURCES),
        apiFetch(API_EVENTS),
        apiFetch(API_ALLOCATIONS)
      ]);
      if (resRes.ok) setResources(await resRes.json());
      if (evRes.ok) setEvents(await evRes.json());
      if (alRes.ok) setAllocations(await alRes.json());
    } catch (err) {
      console.error('Error loading resources data:', err);
      setError('Failed to load data. Check that the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // Summary Metrics matching Image 1
  const totalUnits = resources.reduce((sum, r) => sum + (r.total_quantity || 0), 0);
  const availableUnits = resources.reduce((sum, r) => sum + (r.available_quantity || 0), 0);
  const inUseUnits = Math.max(0, totalUnits - availableUnits);
  const unavailableUnits = resources.filter((r) => r.status === 'Unavailable').length;

  const summaryStats = [
    { label: 'Total Resources', value: totalUnits, icon: Box, bg: 'bg-blue-50', iconBg: 'bg-blue-100 text-blue-600', numColor: 'text-blue-600' },
    { label: 'Available', value: availableUnits, icon: CheckCircle2, bg: 'bg-green-50', iconBg: 'bg-green-100 text-green-600', numColor: 'text-green-600' },
    { label: 'In Use', value: inUseUnits, icon: Users, bg: 'bg-red-50', iconBg: 'bg-red-100 text-red-600', numColor: 'text-red-600' },
    { label: 'Unavailable', value: unavailableUnits, icon: Clock, bg: 'bg-purple-50', iconBg: 'bg-purple-100 text-purple-600', numColor: 'text-purple-600' },
  ];

  const handleOpenAdd = () => {
    setEditingResourceId(null);
    setResourceFormData({
      name: '',
      type: 'AV Equipment',
      total_quantity: 10,
      status: 'Available',
      description: '',
    });
    setFormError('');
    const formSection = document.getElementById('resource-form-section');
    if (formSection) formSection.scrollIntoView({ behavior: 'smooth' });
  };

  const handleOpenEdit = (r) => {
    setEditingResourceId(r.id);
    setResourceFormData({
      name: r.name,
      type: r.type,
      total_quantity: r.total_quantity,
      status: r.status,
      description: r.description || '',
    });
    setFormError('');
    const formSection = document.getElementById('resource-form-section');
    if (formSection) formSection.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSaveResource = async (e) => {
    e.preventDefault();
    setFormError('');

    const qty = parseInt(resourceFormData.total_quantity, 10);
    if (isNaN(qty) || qty < 1) {
      setFormError('Please enter a valid total quantity of 1 or more.');
      return;
    }

    const isEdit = editingResourceId !== null;
    const url = isEdit ? `${API_RESOURCES}/${editingResourceId}` : API_RESOURCES;
    const method = isEdit ? 'PUT' : 'POST';

    const payload = isEdit
      ? {
          ...resourceFormData,
          total_quantity: qty,
          available_quantity: qty,
        }
      : {
          ...resourceFormData,
          total_quantity: qty,
        };

    try {
      const res = await apiFetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const data = await res.json();
        setFormError(errText(data.detail, 'Failed to save resource'));
        return;
      }

      setEditingResourceId(null);
      setResourceFormData({
        name: '',
        type: 'AV Equipment',
        total_quantity: 10,
        status: 'Available',
        description: '',
      });
      loadData();
    } catch (err) {
      setFormError('Failed to connect to backend server');
    }
  };

  const handleDeleteResource = async (id) => {
    if (user?.role !== 'Admin') return;
    if (!window.confirm('Delete this resource item completely?')) return;
    try {
      const res = await apiFetch(`${API_RESOURCES}/${id}`, { method: 'DELETE' });
      if (res.ok) {
        if (editingResourceId === id) setEditingResourceId(null);
        loadData();
      } else {
        const data = await res.json();
        setError(errText(data.detail, 'Failed to delete resource'));
      }
    } catch (err) {
      setError('Failed to connect to backend server');
    }
  };

  // Handle Allocate
  const handleAllocate = async (e) => {
    e.preventDefault();
    setAllocError('');
    setAllocSuccess('');

    if (!selectedEventId) {
      setAllocError('Select an event first.');
      return;
    }
    if (!selectedResourceId) {
      setAllocError('Select a resource first.');
      return;
    }

    const qty = parseInt(allocateQty, 10);
    if (isNaN(qty) || qty < 1) {
      setAllocError('Enter a quantity of 1 or more.');
      return;
    }

    setIsCheckingResource(true);
    try {
      // 1. Conflict check
      const checkRes = await apiFetch(API_CHECK_RESOURCE, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          event_id: parseInt(selectedEventId, 10),
          resource_id: parseInt(selectedResourceId, 10),
          quantity: qty,
        }),
      });
      if (!checkRes.ok) {
        const cd = await checkRes.json();
        setAllocError(errText(cd.detail, 'Conflict check failed.'));
        setIsCheckingResource(false);
        return;
      }
      const checkData = await checkRes.json();
      if (checkData.conflict) {
        setAllocError(checkData.message);
        setIsCheckingResource(false);
        return;
      }

      // 2. Allocate
      const res = await apiFetch(API_ALLOCATIONS, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          event_id: parseInt(selectedEventId, 10),
          resource_id: parseInt(selectedResourceId, 10),
          quantity: qty,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setAllocError(errText(data.detail, 'Allocation failed'));
        return;
      }

      setAllocSuccess(`Successfully allocated ${qty} units to the event!`);
      setSelectedEventId('');
      setSelectedResourceId('');
      setAllocateQty(1);
      loadData();
    } catch (err) {
      setAllocError('Failed to communicate with backend server.');
    } finally {
      setIsCheckingResource(false);
    }
  };

  // Handle Delete Allocation
  const handleDeleteAllocation = async (id) => {
    try {
      const res = await apiFetch(`${API_ALLOCATIONS}/${id}`, { method: 'DELETE' });
      if (res.ok) {
        loadData();
      } else {
        const data = await res.json();
        setError(errText(data.detail, 'Failed to deallocate'));
      }
    } catch (err) {
      setError('Failed to deallocate');
    }
  };

  const filteredResources = resources.filter((r) =>
    r.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    r.type.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const getStatusBadge = (status, availQty) => {
    if (status === 'Unavailable' || availQty === 0) {
      return 'bg-red-100 text-red-700';
    }
    if (status === 'In Use' || (availQty < 5 && availQty > 0)) {
      return 'bg-amber-100 text-amber-700';
    }
    return 'bg-green-100 text-green-700';
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-10">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Resource Management</h1>
        <p className="text-base text-slate-600 mt-1">Manage event resources and their availability.</p>
      </div>

      {/* Summary Cards matching Image 1 */}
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
        <div className="p-12 text-center text-slate-400 font-medium text-base">Loading resources...</div>
      ) : (
        /* Resource List Table Card matching Image 1 */
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 border-b border-slate-100 bg-slate-50/40">
            <h2 className="text-xl font-bold text-[#0b1f3a]">Resource List</h2>

            <div className="flex items-center gap-3">
              <div className="relative w-64 max-w-xs">
                <Search className="absolute left-3.5 top-3 text-slate-400" size={17} />
                <input
                  type="text"
                  placeholder="Search resources..."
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
                  <span>Add Resource</span>
                </button>
              )}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-base">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-sm">
                  <th className="py-3 px-4 w-12">#</th>
                  <th className="py-3 px-4">Resource Name</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4">Total Quantity</th>
                  <th className="py-3 px-4">Available Quantity</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredResources.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-12 text-center text-slate-400 text-base">
                      No resources found matching your criteria.
                    </td>
                  </tr>
                ) : (
                  filteredResources.map((r, idx) => {
                    const statusText = r.status || (r.available_quantity > 0 ? 'Available' : 'Unavailable');
                    return (
                      <tr key={r.id} className="hover:bg-slate-50 transition-colors">
                        <td className="py-3 px-4 text-base text-slate-400 font-mono">{idx + 1}</td>
                        <td className="py-3 px-4 font-semibold text-slate-900 text-base">
                          {r.name}
                          {r.description && (
                            <span className="block text-xs text-slate-400 font-normal">{r.description}</span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-slate-600 text-base">{r.type}</td>
                        <td className="py-3 px-4 text-slate-800 text-base font-semibold">{r.total_quantity}</td>
                        <td className="py-3 px-4 text-slate-800 text-base font-semibold">
                          <span className={r.available_quantity > 0 ? 'text-emerald-700' : 'text-red-700'}>
                            {r.available_quantity}
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          <span className={`inline-flex px-2.5 py-0.5 rounded-full text-sm font-medium ${getStatusBadge(statusText, r.available_quantity)}`}>
                            {statusText}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-center">
                          {!readOnly && (
                            <div className="inline-flex items-center justify-center gap-1.5">
                              <button
                                onClick={() => handleOpenEdit(r)}
                                className="p-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors"
                                title="Edit"
                              >
                                <Edit3 size={15} />
                              </button>
                              {(user?.role === 'Admin') && (
                                <button
                                  onClick={() => handleDeleteResource(r.id)}
                                  className="p-1.5 bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
                                  title="Delete"
                                >
                                  <Trash2 size={15} />
                                </button>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Showing X of Y resources line & Pagination matching Image 1 */}
          <div className="px-6 py-3.5 border-t border-slate-100 flex items-center justify-between text-sm text-slate-500 bg-slate-50/30">
            <span>Showing 1 to {filteredResources.length} of {resources.length} resources</span>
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

      {/* Bottom Side-by-Side Section matching Image 1: Add New Resource on Left + Resource Usage on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        
        {/* Left: Add / Edit Resource Card */}
        {!readOnly && (
          <div id="resource-form-section" className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <h3 className="text-lg font-bold text-[#0b1f3a]">
                {editingResourceId ? 'Edit Resource' : 'Add New Resource'}
              </h3>
              <button
                type="button"
                aria-label="Close resource form"
                onClick={() => { setEditingResourceId(null); }}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-md"
              >
                <X size={18} />
              </button>
            </div>

            {formError && (
              <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            <form onSubmit={handleSaveResource} className="p-6 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Resource Name <span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="Enter resource name"
                    value={resourceFormData.name}
                    onChange={(e) => setResourceFormData({ ...resourceFormData, name: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                  />
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Type <span className="text-rose-500">*</span>
                  </label>
                  <select
                    aria-label="Resource Type"
                    value={resourceFormData.type}
                    onChange={(e) => setResourceFormData({ ...resourceFormData, type: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                  >
                    <option value="AV Equipment">AV Equipment</option>
                    <option value="IT Equipment">IT Equipment</option>
                    <option value="Furniture">Furniture</option>
                    <option value="Logistics">Logistics</option>
                    <option value="Personnel">Personnel</option>
                    <option value="Stationery">Stationery</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Total Quantity <span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="number"
                    min="1"
                    required
                    placeholder="Enter total quantity"
                    value={resourceFormData.total_quantity}
                    onChange={(e) => setResourceFormData({ ...resourceFormData, total_quantity: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Availability Status <span className="text-rose-500">*</span>
                  </label>
                  <select
                    aria-label="Resource Status"
                    value={resourceFormData.status}
                    onChange={(e) => setResourceFormData({ ...resourceFormData, status: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 bg-white text-slate-800"
                  >
                    <option value="Available">Available</option>
                    <option value="In Use">In Use</option>
                    <option value="Unavailable">Unavailable</option>
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-sm font-semibold text-slate-700 mb-1">Description</label>
                  <textarea
                    rows="3"
                    placeholder="Enter description (optional)..."
                    value={resourceFormData.description}
                    onChange={(e) => setResourceFormData({ ...resourceFormData, description: e.target.value })}
                    className="w-full px-3 py-2 text-base rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setEditingResourceId(null)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg text-sm font-medium transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium transition-colors shadow-xs"
                >
                  Save Resource
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Right: Resource Usage Table matching Image 1 */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <h3 className="text-lg font-bold text-[#0b1f3a]">Resource Usage</h3>
            <span className="text-xs text-slate-500">{allocations.length} active allocation(s)</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50 text-slate-600 font-semibold text-xs">
                  <th className="py-3 px-4">Resource</th>
                  <th className="py-3 px-4">Event Name</th>
                  <th className="py-3 px-4">Quantity Allocated</th>
                  <th className="py-3 px-4">Status</th>
                  {!readOnly && <th className="py-3 px-4 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {allocations.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 px-4 text-center text-slate-400 text-sm">
                      No active resource allocations.
                    </td>
                  </tr>
                ) : (
                  allocations.map((a) => (
                    <tr key={a.id} className="hover:bg-slate-50 transition-colors">
                      <td className="py-3 px-4 font-semibold text-slate-900">{a.resource_name}</td>
                      <td className="py-3 px-4 text-slate-600">{a.event_name}</td>
                      <td className="py-3 px-4 font-bold text-slate-800">{a.quantity_allocated}</td>
                      <td className="py-3 px-4">
                        <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-700">
                          In Use
                        </span>
                      </td>
                      {!readOnly && (
                        <td className="py-3 px-4 text-right">
                          <button
                            onClick={() => handleDeleteAllocation(a.id)}
                            className="text-xs text-red-600 hover:text-red-800 hover:underline font-semibold"
                            title="Return allocated units"
                          >
                            Return
                          </button>
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Quick Resource Allocation Form */}
          {!readOnly && (
            <div className="p-4 bg-slate-50/70 border-t border-slate-100">
              <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">Allocate Resource to Event</h4>
              
              {allocError && (
                <div className="mb-3 p-2 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center gap-1.5">
                  <AlertTriangle size={14} className="shrink-0" />
                  <span>{allocError}</span>
                </div>
              )}
              {allocSuccess && (
                <div className="mb-3 p-2 bg-green-50 border border-green-200 text-green-700 text-xs rounded-lg flex items-center gap-1.5">
                  <CheckCircle2 size={14} className="shrink-0" />
                  <span>{allocSuccess}</span>
                </div>
              )}

              <form onSubmit={handleAllocate} className="grid grid-cols-1 sm:grid-cols-4 gap-2">
                <select
                  aria-label="Select Event for allocation"
                  value={selectedEventId}
                  onChange={(e) => setSelectedEventId(e.target.value)}
                  className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-white text-slate-800"
                >
                  <option value="">Select Event</option>
                  {events.map((e) => (
                    <option key={e.id} value={e.id}>{e.name} ({e.date})</option>
                  ))}
                </select>

                <select
                  aria-label="Select Resource to allocate"
                  value={selectedResourceId}
                  onChange={(e) => setSelectedResourceId(e.target.value)}
                  className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-white text-slate-800"
                >
                  <option value="">Select Resource</option>
                  {resources.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name} ({r.available_quantity} avail)
                    </option>
                  ))}
                </select>

                <input
                  aria-label="Allocation quantity"
                  type="number"
                  min="1"
                  placeholder="Qty"
                  value={allocateQty}
                  onChange={(e) => setAllocateQty(e.target.value)}
                  className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 text-slate-800"
                />

                <button
                  type="submit"
                  disabled={isCheckingResource}
                  className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs rounded-lg transition-colors shadow-xs"
                >
                  {isCheckingResource ? 'Checking...' : 'Allocate'}
                </button>
              </form>
            </div>
          )}
        </div>

      </div>
    </div>
  );
}