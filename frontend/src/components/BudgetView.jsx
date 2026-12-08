import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Wallet, 
  Plus, 
  Pencil, 
  Trash2, 
  CheckCircle2, 
  XCircle, 
  AlertTriangle, 
  Filter, 
  Search, 
  ArrowUpDown,
  FileText,
  Clock,
  TrendingUp,
  AlertCircle
} from 'lucide-react';
import { apiFetch, apiFetchWithMeta, formatINR, errText } from '../utils/api';
import { todayISO } from '../utils/date';

const API = `${API_BASE_URL}/api`;
const CATEGORIES = ['Venue', 'Catering', 'Staffing', 'Marketing', 'Logistics', 'Equipment'];

export default function BudgetView({ user }) {
  const role = user?.role || 'Admin';
  const isAdmin = role === 'Admin';

  const [events, setEvents] = useState([]);
  const [selectedEventId, setSelectedEventId] = useState('');
  const [budgetMetrics, setBudgetMetrics] = useState(null);
  const [expenses, setExpenses] = useState([]);
  const [vendors, setVendors] = useState([]);
  
  // Loading & Error States
  const [isLoading, setIsLoading] = useState(true);
  const [isActionLoading, setIsActionLoading] = useState(false);
  const [error, setError] = useState(null);
  const [successBanner, setSuccessBanner] = useState('');

  // Filtering & Pagination
  const [statusFilter, setStatusFilter] = useState('All');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [totalCount, setTotalCount] = useState(0);

  // Modals
  const [showBudgetModal, setShowBudgetModal] = useState(false);
  const [budgetForm, setBudgetForm] = useState({ total_budget: '', notes: '' });

  const [showExpenseModal, setShowExpenseModal] = useState(false);
  const [editingExpense, setEditingExpense] = useState(null);
  const [expenseForm, setExpenseForm] = useState({
    category: 'Venue',
    description: '',
    amount: '',
    expense_date: todayISO(),
    vendor_id: '',
    allow_over_budget: false,
  });

  // Rejection Dialog Modal
  const [rejectModalData, setRejectModalData] = useState(null);
  const [rejectReason, setRejectReason] = useState('');

  // Over-budget Approval Prompt for Admin
  const [overBudgetPrompt, setOverBudgetPrompt] = useState(null);

  // Fetch initial events
  useEffect(() => {
    const fetchEvents = async () => {
      try {
        const res = await apiFetch(`${API}/events`);
        if (res.ok) {
          const data = await res.json();
          setEvents(data);
          if (data.length > 0) {
            setSelectedEventId(String(data[0].id));
          }
        }
      } catch (err) {
        setError('Failed to load events.');
      }
    };
    fetchEvents();

    // Fetch vendors for assignment selector
    apiFetch(`${API}/vendors`)
      .then((r) => r.ok ? r.json() : [])
      .then((data) => setVendors(data))
      .catch(() => {});
  }, []);

  // Fetch budget metrics and expenses whenever selected event or filters change
  const loadBudgetData = async () => {
    if (!selectedEventId) return;
    setIsLoading(true);
    setError(null);
    try {
      // 1. Fetch Event Budget
      const bRes = await apiFetch(`${API}/events/${selectedEventId}/budget`);
      if (bRes.ok) {
        const bData = await bRes.json();
        setBudgetMetrics(bData);
        setBudgetForm({
          total_budget: bData.total_budget || '',
          notes: bData.notes || '',
        });
      } else {
        const err = await bRes.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to load event budget metrics.'));
      }

      // 2. Fetch Expenses with pagination & filtering
      let url = `${API}/expenses?event_id=${selectedEventId}&page=${page}&page_size=${pageSize}`;
      if (statusFilter !== 'All') url += `&status=${statusFilter}`;
      if (categoryFilter !== 'All') url += `&category=${categoryFilter}`;

      const { data, total, ok, response } = await apiFetchWithMeta(url);
      if (ok) {
        setExpenses(data || []);
        setTotalCount(total !== null ? total : (data ? data.length : 0));
      } else {
        const err = await response.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to load expenses.'));
      }
    } catch (err) {
      setError('Network error while loading budget data.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (selectedEventId) {
      loadBudgetData();
    }
  }, [selectedEventId, statusFilter, categoryFilter, page, pageSize]);

  // Set Budget Handler
  const handleSaveBudget = async (e) => {
    e.preventDefault();
    setIsActionLoading(true);
    setError(null);
    try {
      const payload = {
        total_budget: parseFloat(budgetForm.total_budget),
        notes: budgetForm.notes ? budgetForm.notes.trim() : null,
      };
      const res = await apiFetch(`${API}/events/${selectedEventId}/budget`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        setShowBudgetModal(false);
        setSuccessBanner('Event budget updated successfully!');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadBudgetData();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to update budget.'));
      }
    } catch (err) {
      setError('Error updating budget.');
    } finally {
      setIsActionLoading(false);
    }
  };

  // Add / Edit Expense Handler
  const handleSaveExpense = async (e) => {
    e.preventDefault();
    setIsActionLoading(true);
    setError(null);
    try {
      const payload = {
        event_id: parseInt(selectedEventId, 10),
        category: expenseForm.category,
        description: expenseForm.description.trim(),
        amount: parseFloat(expenseForm.amount),
        expense_date: expenseForm.expense_date || todayISO(),
        vendor_id: expenseForm.vendor_id ? parseInt(expenseForm.vendor_id, 10) : null,
      };

      let res;
      if (editingExpense) {
        let url = `${API}/expenses/${editingExpense.id}`;
        if (isAdmin && expenseForm.allow_over_budget) {
          url += '?allow_over_budget=true';
        }
        res = await apiFetch(url, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
      } else {
        let url = `${API}/expenses`;
        if (isAdmin && expenseForm.allow_over_budget) {
          url += '?allow_over_budget=true';
        }
        res = await apiFetch(url, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }

      if (res.ok) {
        setShowExpenseModal(false);
        setEditingExpense(null);
        setSuccessBanner(editingExpense ? 'Expense updated successfully!' : 'Expense added successfully!');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadBudgetData();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to save expense.'));
      }
    } catch (err) {
      setError('Error saving expense.');
    } finally {
      setIsActionLoading(false);
    }
  };

  // Delete Expense Handler
  const handleDeleteExpense = async (id) => {
    if (!window.confirm('Are you sure you want to delete this expense?')) return;
    setIsActionLoading(true);
    try {
      const res = await apiFetch(`${API}/expenses/${id}`, { method: 'DELETE' });
      if (res.ok) {
        setSuccessBanner('Expense deleted successfully.');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadBudgetData();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to delete expense.'));
      }
    } catch (err) {
      setError('Error deleting expense.');
    } finally {
      setIsActionLoading(false);
    }
  };

  // Approve Expense Handler
  const handleApproveExpense = async (id, allowOver = false) => {
    setIsActionLoading(true);
    setError(null);
    setOverBudgetPrompt(null);
    try {
      const url = `${API}/expenses/${id}/approve${allowOver ? '?allow_over_budget=true' : ''}`;
      const res = await apiFetch(url, { method: 'POST' });
      if (res.ok) {
        setSuccessBanner('Expense approved successfully!');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadBudgetData();
      } else {
        const data = await res.json().catch(() => ({}));
        const detail = errText(data.detail, 'Failed to approve expense.');
        if (isAdmin && detail.includes('would exceed the event budget')) {
          setOverBudgetPrompt({ id, detail });
        } else {
          setError(detail);
        }
      }
    } catch (err) {
      setError('Error approving expense.');
    } finally {
      setIsActionLoading(false);
    }
  };

  // Reject Expense Handler
  const handleConfirmReject = async (e) => {
    e.preventDefault();
    if (!rejectReason.trim()) {
      alert('A reason is required to reject an expense.');
      return;
    }
    setIsActionLoading(true);
    try {
      const res = await apiFetch(`${API}/expenses/${rejectModalData.id}/reject`, {
        method: 'POST',
        body: JSON.stringify({ reason: rejectReason.trim() }),
      });
      if (res.ok) {
        setRejectModalData(null);
        setRejectReason('');
        setSuccessBanner('Expense request rejected.');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadBudgetData();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to reject expense.'));
      }
    } catch (err) {
      setError('Error rejecting expense.');
    } finally {
      setIsActionLoading(false);
    }
  };

  // Open Edit Expense Modal
  const openEditModal = (exp) => {
    setEditingExpense(exp);
    setExpenseForm({
      category: exp.category,
      description: exp.description,
      amount: exp.amount,
      expense_date: exp.expense_date || todayISO(),
      vendor_id: exp.vendor_id ? String(exp.vendor_id) : '',
      allow_over_budget: false,
    });
    setShowExpenseModal(true);
  };

  // Open Add Expense Modal
  const openAddModal = () => {
    setEditingExpense(null);
    setExpenseForm({
      category: 'Venue',
      description: '',
      amount: '',
      expense_date: todayISO(),
      vendor_id: '',
      allow_over_budget: false,
    });
    setShowExpenseModal(true);
  };

  // Utilization Bar Color
  const getUtilizationColor = (pct) => {
    if (pct === null || pct === undefined) return 'bg-slate-300';
    if (pct > 100) return 'bg-red-500';
    if (pct >= 75) return 'bg-amber-500';
    return 'bg-emerald-500';
  };

  // Filtered expenses for client search
  const displayedExpenses = expenses.filter((exp) => {
    if (!searchTerm) return true;
    const term = searchTerm.toLowerCase();
    return (
      exp.description.toLowerCase().includes(term) ||
      exp.category.toLowerCase().includes(term) ||
      (exp.vendor_name && exp.vendor_name.toLowerCase().includes(term)) ||
      (exp.requested_by_name && exp.requested_by_name.toLowerCase().includes(term))
    );
  });

  const pendingExpenses = expenses.filter((exp) => exp.status === 'Pending');

  return (
    <div className="space-y-8">
      {/* Page Header & Event Selector */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Budget & Expense Tracking</h1>
          <p className="text-slate-600 text-sm mt-1">
            Monitor real-time event budget allocations, category expenditures, vendor requests, and approvals.
          </p>
        </div>

        <div className="flex items-center flex-wrap gap-3">
          {/* Event Selector */}
          <div className="flex items-center gap-2 bg-white px-3 py-1.5 rounded-lg border border-slate-200 shadow-2xs">
            <span className="text-xs font-semibold text-slate-600">Event:</span>
            <select
              aria-label="Select Event"
              value={selectedEventId}
              onChange={(e) => {
                setSelectedEventId(e.target.value);
                setPage(1);
              }}
              className="text-sm font-bold text-slate-800 bg-transparent focus:outline-none cursor-pointer"
            >
              {events.map((evt) => (
                <option key={evt.id} value={evt.id}>
                  {evt.name} ({evt.date})
                </option>
              ))}
            </select>
          </div>

          {/* Action Buttons */}
          <button
            onClick={() => setShowBudgetModal(true)}
            className="flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-200 hover:border-blue-400 text-slate-700 hover:text-blue-600 font-medium text-sm rounded-lg transition-colors shadow-2xs"
          >
            <Pencil size={15} />
            <span>Set Budget</span>
          </button>

          <button
            onClick={openAddModal}
            className="flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-lg shadow-sm transition-all"
          >
            <Plus size={16} />
            <span>Add Expense</span>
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

      {/* Admin Over-Budget Prompt Banner */}
      {overBudgetPrompt && (
        <div className="p-4 bg-amber-50 border border-amber-300 rounded-lg text-amber-900 text-sm shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle size={20} className="text-amber-600 shrink-0" />
            <div>
              <p className="font-semibold">{overBudgetPrompt.detail}</p>
              <p className="text-xs text-amber-700">As Administrator, you can approve this expense over the budget.</p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => handleApproveExpense(overBudgetPrompt.id, true)}
              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-medium text-xs rounded-lg transition-colors shadow-2xs"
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

      {/* 5 Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {/* Total Budget */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Total Budget</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Wallet size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(budgetMetrics?.total_budget)}
          </div>
          <div className="text-xs text-slate-600 mt-1">
            Allocated event funds
          </div>
        </div>

        {/* Approved Expenses */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Approved Expenses</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <CheckCircle2 size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(budgetMetrics?.approved_expenses)}
          </div>
          <div className="text-xs text-slate-600 mt-1">
            {budgetMetrics?.approved_count || 0} approved line items
          </div>
        </div>

        {/* Pending Expenses */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Pending Requests</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(budgetMetrics?.pending_expenses)}
          </div>
          <div className="text-xs text-slate-600 mt-1">
            {budgetMetrics?.pending_count || 0} awaiting approval
          </div>
        </div>

        {/* Remaining Budget */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Remaining Budget</span>
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <TrendingUp size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {formatINR(budgetMetrics?.remaining_budget)}
          </div>
          <div className="text-xs text-slate-600 mt-1">
            Available unspent balance
          </div>
        </div>

        {/* Utilization */}
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Utilization</span>
            <span className="text-xs font-bold text-slate-700">
              {budgetMetrics?.utilization_percent != null ? `${budgetMetrics.utilization_percent}%` : '0%'}
            </span>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-3 mb-2 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${getUtilizationColor(budgetMetrics?.utilization_percent)}`}
              style={{ width: `${Math.min(budgetMetrics?.utilization_percent || 0, 100)}%` }}
            />
          </div>
          <div className="text-[11px] text-slate-600 flex items-center justify-between">
            <span>Target &lt; 75%</span>
            <span>{budgetMetrics?.utilization_percent >= 100 ? 'Over Budget' : 'Within Budget'}</span>
          </div>
        </div>
      </div>

      {/* Category Breakdown & Pending Approvals Section */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (7 cols): Category Breakdown Bars */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="font-bold text-base text-slate-800">Expenditure by Category</h2>
              <p className="text-xs text-slate-500">Distribution across operational expense heads</p>
            </div>
          </div>

          <div className="space-y-4">
            {(budgetMetrics?.by_category || []).map((cat) => {
              const totalBud = budgetMetrics?.total_budget || 1;
              const appPct = totalBud > 0 ? (cat.approved / totalBud) * 100 : 0;
              const pendPct = totalBud > 0 ? (cat.pending / totalBud) * 100 : 0;

              return (
                <div key={cat.category} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-700">{cat.category}</span>
                    <div className="space-x-2 font-mono">
                      <span className="font-bold text-slate-900">{formatINR(cat.approved)}</span>
                      {cat.pending > 0 && (
                        <span className="text-amber-700 font-semibold">(+{formatINR(cat.pending)} pending)</span>
                      )}
                    </div>
                  </div>

                  {/* Progress Bar Container */}
                  <div className="w-full bg-slate-100 rounded-full h-2.5 overflow-hidden flex">
                    <div
                      className="bg-blue-600 h-full rounded-l-full"
                      style={{ width: `${Math.min(appPct, 100)}%` }}
                      title={`Approved: ${formatINR(cat.approved)}`}
                    />
                    {cat.pending > 0 && (
                      <div
                        className="bg-amber-400 h-full"
                        style={{ width: `${Math.min(pendPct, 100 - appPct)}%` }}
                        title={`Pending: ${formatINR(cat.pending)}`}
                      />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right Column (5 cols): Pending Approvals Quick Panel */}
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4 flex flex-col">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Clock size={18} className="text-amber-500" />
              <h2 className="font-bold text-base text-slate-800">Pending Approvals</h2>
            </div>
            <span className="px-2 py-0.5 bg-amber-50 text-amber-700 text-xs font-semibold rounded-full">
              {pendingExpenses.length} Requests
            </span>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto max-h-[300px] pr-1">
            {pendingExpenses.length === 0 ? (
              <div className="py-12 text-center text-slate-400 text-xs">
                No pending expense requests for this event.
              </div>
            ) : (
              pendingExpenses.map((exp) => (
                <div
                  key={exp.id}
                  className="p-3.5 rounded-xl border border-amber-100 bg-amber-50/40 space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between font-semibold">
                    <span className="text-slate-800 font-bold">{exp.category}</span>
                    <span className="font-mono text-sm text-slate-900 font-bold">{formatINR(exp.amount)}</span>
                  </div>
                  <p className="text-slate-700 leading-snug">{exp.description}</p>
                  <div className="text-[11px] text-slate-700 flex items-center justify-between pt-1 border-t border-amber-200/50">
                    <span>By: {exp.vendor_name || exp.requested_by_name || 'Vendor'}</span>
                    <span>{exp.expense_date}</span>
                  </div>
                  <div className="flex items-center justify-end gap-2 pt-1">
                    <button
                      onClick={() => handleApproveExpense(exp.id)}
                      disabled={isActionLoading}
                      className="px-2.5 py-1 bg-emerald-800 hover:bg-emerald-900 text-white font-medium rounded-md text-[11px] transition-colors shadow-2xs flex items-center gap-1"
                    >
                      <CheckCircle2 size={13} />
                      <span>Approve</span>
                    </button>
                    <button
                      onClick={() => {
                        setRejectModalData(exp);
                        setRejectReason('');
                      }}
                      disabled={isActionLoading}
                      className="px-2.5 py-1 bg-red-600 hover:bg-red-700 text-white font-medium rounded-md text-[11px] transition-colors shadow-2xs flex items-center gap-1"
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
      </div>

      {/* Expenses Management Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {/* Table Filter Toolbar */}
        <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center flex-wrap gap-2.5">
            {/* Search Input */}
            <div className="relative">
              <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search description, category..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-8 pr-3 py-1.5 bg-white border border-slate-200 rounded-lg text-xs w-48 sm:w-60 focus:outline-none focus:border-blue-500"
              />
            </div>

            {/* Category Filter */}
            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
                setPage(1);
              }}
              className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
            >
              <option value="All">All Categories</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>

            {/* Status Filter */}
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
            >
              <option value="All">All Statuses</option>
              <option value="Approved">Approved</option>
              <option value="Pending">Pending</option>
              <option value="Rejected">Rejected</option>
            </select>
          </div>

          <div className="text-xs text-slate-500 font-medium">
            Showing {displayedExpenses.length} of {totalCount} expenses
          </div>
        </div>

        {/* Table Content */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-xs">
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4">Description</th>
                <th className="py-3 px-4 text-right">Amount</th>
                <th className="py-3 px-4">Requested By</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4">Notes / Decided By</th>
                <th className="py-3 px-4 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    <div className="inline-flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                      <span>Loading expenses...</span>
                    </div>
                  </td>
                </tr>
              ) : displayedExpenses.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    No expense records found matching current criteria.
                  </td>
                </tr>
              ) : (
                displayedExpenses.map((exp) => (
                  <tr key={exp.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono text-slate-600">{exp.expense_date}</td>
                    <td className="py-3 px-4 font-semibold text-slate-800">{exp.category}</td>
                    <td className="py-3 px-4 text-slate-700 max-w-xs truncate" title={exp.description}>
                      {exp.description}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      {formatINR(exp.amount)}
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      <div>{exp.vendor_name || exp.requested_by_name || 'System'}</div>
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          exp.status === 'Approved'
                            ? 'bg-emerald-100 text-emerald-700'
                            : exp.status === 'Pending'
                            ? 'bg-amber-100 text-amber-700'
                            : 'bg-red-100 text-red-700'
                        }`}
                      >
                        {exp.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-500 max-w-xs truncate">
                      {exp.decision_note ? (
                        <span className="italic" title={exp.decision_note}>
                          "{exp.decision_note}"
                        </span>
                      ) : exp.decided_by_name ? (
                        <span>By {exp.decided_by_name}</span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <div className="flex items-center justify-center gap-1.5">
                        {exp.status === 'Pending' ? (
                          <>
                            <button
                              onClick={() => handleApproveExpense(exp.id)}
                              className="p-1 text-emerald-600 hover:bg-emerald-50 rounded"
                              title="Approve"
                            >
                              <CheckCircle2 size={16} />
                            </button>
                            <button
                              onClick={() => {
                                setRejectModalData(exp);
                                setRejectReason('');
                              }}
                              className="p-1 text-red-600 hover:bg-red-50 rounded"
                              title="Reject"
                            >
                              <XCircle size={16} />
                            </button>
                          </>
                        ) : null}
                        <button
                          onClick={() => openEditModal(exp)}
                          className="p-1 text-slate-400 hover:text-blue-600 hover:bg-blue-50 rounded"
                          title="Edit"
                        >
                          <Pencil size={15} />
                        </button>
                        <button
                          onClick={() => handleDeleteExpense(exp.id)}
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

        {/* Pagination Bar */}
        <div className="px-6 py-3 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between text-xs text-slate-500">
          <div>
            Page {page} of {Math.max(1, Math.ceil(totalCount / pageSize))}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50"
            >
              Previous
            </button>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={page * pageSize >= totalCount}
              className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Set Budget Modal */}
      {showBudgetModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-md w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-lg text-slate-800">Set Event Budget</h3>
              <button type="button" aria-label="Close dialog" onClick={() => setShowBudgetModal(false)} className="text-slate-400 hover:text-slate-600 font-bold">✕</button>
            </div>
            <form onSubmit={handleSaveBudget} className="space-y-4 text-sm">
              <div>
                <label htmlFor="budget-total-input" className="block text-xs font-semibold text-slate-600 mb-1">
                  Total Budget Amount (₹) *
                </label>
                <input
                  id="budget-total-input"
                  aria-label="Total Budget Amount"
                  type="number"
                  step="0.01"
                  min="1"
                  max="100000000"
                  required
                  value={budgetForm.total_budget}
                  onChange={(e) => setBudgetForm({ ...budgetForm, total_budget: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  placeholder="e.g. 500000"
                />
              </div>

              <div>
                <label htmlFor="budget-notes-input" className="block text-xs font-semibold text-slate-600 mb-1">
                  Budget Notes (Optional)
                </label>
                <textarea
                  id="budget-notes-input"
                  aria-label="Budget Notes"
                  rows={3}
                  value={budgetForm.notes}
                  onChange={(e) => setBudgetForm({ ...budgetForm, notes: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  placeholder="Notes on budget approval or allocation source..."
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowBudgetModal(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 text-xs font-medium rounded-lg hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isActionLoading}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg shadow-sm"
                >
                  {isActionLoading ? 'Saving...' : 'Update Budget'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add / Edit Expense Modal */}
      {showExpenseModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-lg w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-lg text-slate-800">
                {editingExpense ? 'Edit Expense' : 'Add New Expense'}
              </h3>
              <button type="button" aria-label="Close dialog" onClick={() => setShowExpenseModal(false)} className="text-slate-400 hover:text-slate-600 font-bold">✕</button>
            </div>
            <form onSubmit={handleSaveExpense} className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="exp-category-select" className="block text-xs font-semibold text-slate-600 mb-1">
                    Category *
                  </label>
                  <select
                    id="exp-category-select"
                    aria-label="Expense Category"
                    value={expenseForm.category}
                    onChange={(e) => setExpenseForm({ ...expenseForm, category: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-medium focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="exp-amount-input" className="block text-xs font-semibold text-slate-600 mb-1">
                    Amount (₹) *
                  </label>
                  <input
                    id="exp-amount-input"
                    aria-label="Expense Amount"
                    type="number"
                    step="0.01"
                    min="0.01"
                    max="100000000"
                    required
                    value={expenseForm.amount}
                    onChange={(e) => setExpenseForm({ ...expenseForm, amount: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                    placeholder="e.g. 25000"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="exp-desc-input" className="block text-xs font-semibold text-slate-600 mb-1">
                  Description *
                </label>
                <input
                  id="exp-desc-input"
                  aria-label="Expense Description"
                  type="text"
                  required
                  value={expenseForm.description}
                  onChange={(e) => setExpenseForm({ ...expenseForm, description: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  placeholder="Details of the expenditure..."
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="exp-date-input" className="block text-xs font-semibold text-slate-600 mb-1">
                    Date *
                  </label>
                  <input
                    id="exp-date-input"
                    aria-label="Expense Date"
                    type="date"
                    required
                    value={expenseForm.expense_date}
                    onChange={(e) => setExpenseForm({ ...expenseForm, expense_date: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label htmlFor="exp-vendor-select" className="block text-xs font-semibold text-slate-600 mb-1">
                    Associated Vendor (Optional)
                  </label>
                  <select
                    id="exp-vendor-select"
                    aria-label="Associated Vendor"
                    value={expenseForm.vendor_id}
                    onChange={(e) => setExpenseForm({ ...expenseForm, vendor_id: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  >
                    <option value="">None / Internal</option>
                    {vendors.map((v) => (
                      <option key={v.id} value={v.id}>{v.company_name}</option>
                    ))}
                  </select>
                </div>
              </div>

              {isAdmin && (
                <div className="flex items-center gap-2 pt-2">
                  <input
                    type="checkbox"
                    id="allowOverBudget"
                    checked={expenseForm.allow_over_budget}
                    onChange={(e) => setExpenseForm({ ...expenseForm, allow_over_budget: e.target.checked })}
                    className="rounded text-blue-600 focus:ring-blue-500 h-4 w-4"
                  />
                  <label htmlFor="allowOverBudget" className="text-xs text-slate-700 font-medium cursor-pointer">
                    Admin Override: Allow expenditure exceeding total budget
                  </label>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowExpenseModal(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 text-xs font-medium rounded-lg hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isActionLoading}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg shadow-sm"
                >
                  {isActionLoading ? 'Saving...' : editingExpense ? 'Save Changes' : 'Add Expense'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject Reason Modal */}
      {rejectModalData && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-lg text-red-600 flex items-center gap-2">
                <XCircle size={20} />
                <span>Reject Expense Request</span>
              </h3>
              <button onClick={() => setRejectModalData(null)} className="text-slate-400 hover:text-slate-600 font-bold">✕</button>
            </div>
            <form onSubmit={handleConfirmReject} className="space-y-4 text-sm">
              <p className="text-xs text-slate-600">
                Please enter a clear reason for rejecting the request for{' '}
                <strong className="text-slate-800">{formatINR(rejectModalData.amount)}</strong> ({rejectModalData.description}):
              </p>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Rejection Reason (Required) *
                </label>
                <textarea
                  rows={3}
                  required
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-red-500 focus:outline-none"
                  placeholder="e.g. Staffing is already covered by the venue contract."
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setRejectModalData(null)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 text-xs font-medium rounded-lg hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isActionLoading || !rejectReason.trim()}
                  className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-xs font-medium rounded-lg shadow-sm disabled:opacity-50"
                >
                  {isActionLoading ? 'Rejecting...' : 'Confirm Rejection'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
