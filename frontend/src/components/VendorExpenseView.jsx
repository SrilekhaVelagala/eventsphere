import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { 
  Receipt, 
  Plus, 
  Pencil, 
  Trash2, 
  CheckCircle2, 
  Clock, 
  XCircle, 
  AlertTriangle,
  Building,
  Info
} from 'lucide-react';
import { apiFetch, formatINR, errText } from '../utils/api';
import { todayISO } from '../utils/date';

const API = `${API_BASE_URL}/api`;
const CATEGORIES = ['Venue', 'Catering', 'Staffing', 'Marketing', 'Logistics', 'Equipment'];

export default function VendorExpenseView({ user }) {
  const [assignedEvents, setAssignedEvents] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 50;
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successBanner, setSuccessBanner] = useState('');

  // Modal State
  const [showModal, setShowModal] = useState(false);
  const [editingExpense, setEditingExpense] = useState(null);
  const [form, setForm] = useState({
    event_id: '',
    category: 'Equipment',
    description: '',
    amount: '',
    expense_date: todayISO(),
  });

  const totalPages = Math.ceil(expenses.length / pageSize) || 1;
  const pagedExpenses = expenses.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  // Load Vendor's assigned events and own expenses
  const loadData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [eventsRes, expRes] = await Promise.all([
        apiFetch(`${API}/events`),
        apiFetch(`${API}/expenses`),
      ]);

      if (eventsRes.ok) {
        const evts = await eventsRes.json();
        setAssignedEvents(evts || []);
        if (evts.length > 0 && !form.event_id) {
          setForm((prev) => ({ ...prev, event_id: String(evts[0].id) }));
        }
      }

      if (expRes.ok) {
        const exps = await expRes.json();
        setExpenses(exps || []);
      } else {
        const err = await expRes.json().catch(() => ({}));
        setError(errText(err.detail, 'Failed to load expense requests.'));
      }
    } catch (err) {
      setError('Network error loading vendor expense data.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [user]);

  // Submit / Edit Handler
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.event_id) {
      alert('You must select an assigned event.');
      return;
    }
    setIsSubmitting(true);
    setError(null);
    try {
      const payload = {
        event_id: parseInt(form.event_id, 10),
        category: form.category,
        description: form.description.trim(),
        amount: parseFloat(form.amount),
        expense_date: form.expense_date || todayISO(),
      };

      let res;
      if (editingExpense) {
        res = await apiFetch(`${API}/expenses/${editingExpense.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
      } else {
        res = await apiFetch(`${API}/expenses`, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }

      if (res.ok) {
        setShowModal(false);
        setEditingExpense(null);
        setSuccessBanner(editingExpense ? 'Expense request updated!' : 'Expense request submitted for review!');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadData();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to submit expense request.'));
      }
    } catch (err) {
      setError('Error submitting expense request.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Withdraw / Delete Pending Request
  const handleWithdraw = async (id) => {
    if (!window.confirm('Are you sure you want to withdraw this pending expense request?')) return;
    try {
      const res = await apiFetch(`${API}/expenses/${id}`, { method: 'DELETE' });
      if (res.ok) {
        setSuccessBanner('Expense request withdrawn.');
        setTimeout(() => setSuccessBanner(''), 4000);
        await loadData();
      } else {
        const data = await res.json().catch(() => ({}));
        setError(errText(data.detail, 'Failed to withdraw expense request.'));
      }
    } catch (err) {
      setError('Error withdrawing expense request.');
    }
  };

  const openAddModal = () => {
    setEditingExpense(null);
    setForm({
      event_id: assignedEvents.length > 0 ? String(assignedEvents[0].id) : '',
      category: 'Equipment',
      description: '',
      amount: '',
      expense_date: todayISO(),
    });
    setShowModal(true);
  };

  const openEditModal = (exp) => {
    setEditingExpense(exp);
    setForm({
      event_id: String(exp.event_id),
      category: exp.category,
      description: exp.description,
      amount: exp.amount,
      expense_date: exp.expense_date || todayISO(),
    });
    setShowModal(true);
  };

  // Metrics
  const totalAmount = expenses.reduce((sum, e) => sum + (e.amount || 0), 0);
  const approvedExpenses = expenses.filter((e) => e.status === 'Approved');
  const approvedTotal = approvedExpenses.reduce((sum, e) => sum + (e.amount || 0), 0);
  const pendingExpenses = expenses.filter((e) => e.status === 'Pending');
  const pendingTotal = pendingExpenses.reduce((sum, e) => sum + (e.amount || 0), 0);
  const rejectedExpenses = expenses.filter((e) => e.status === 'Rejected');

  return (
    <div className="space-y-8 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Expense Requests</h1>
          <p className="text-slate-600 text-sm mt-1">
            Submit operational reimbursement and equipment expense requests for your assigned events.
          </p>
        </div>

        <div>
          <button
            onClick={openAddModal}
            disabled={assignedEvents.length === 0}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-lg shadow-sm transition-all disabled:opacity-50"
          >
            <Plus size={16} />
            <span>Submit Expense Request</span>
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

      {/* 4 Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Total Requested</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Receipt size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">{formatINR(totalAmount)}</div>
          <div className="text-xs text-slate-600 mt-1">{expenses.length} total submissions</div>
        </div>

        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Approved</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <CheckCircle2 size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-emerald-700">{formatINR(approvedTotal)}</div>
          <div className="text-xs text-slate-600 mt-1">{approvedExpenses.length} approved by organizers</div>
        </div>

        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Pending Review</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-amber-700">{formatINR(pendingTotal)}</div>
          <div className="text-xs text-slate-600 mt-1">{pendingExpenses.length} awaiting decision</div>
        </div>

        <div className="p-5 rounded-xl border border-slate-200 bg-white shadow-2xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-600 uppercase tracking-wider">Rejected</span>
            <div className="w-8 h-8 rounded-lg bg-red-50 text-red-600 flex items-center justify-center">
              <XCircle size={16} />
            </div>
          </div>
          <div className="text-2xl font-bold text-red-700">{rejectedExpenses.length}</div>
          <div className="text-xs text-slate-600 mt-1">Review feedback notes below</div>
        </div>
      </div>

      {/* Requests Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-2">
            <Receipt size={18} className="text-blue-600" />
            <h3 className="font-bold text-base text-slate-800">My Expense Requests</h3>
          </div>
          <span className="text-xs font-semibold px-2 py-0.5 bg-slate-100 text-slate-600 rounded-full">
            {expenses.length} Records
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold text-xs">
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Event</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4">Description</th>
                <th className="py-3 px-4 text-right">Amount</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4">Decision Feedback</th>
                <th className="py-3 px-4 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    <div className="inline-flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                      <span>Loading requests...</span>
                    </div>
                  </td>
                </tr>
              ) : expenses.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    No expense requests submitted yet. Use "Submit Expense Request" to request funds.
                  </td>
                </tr>
              ) : (
                pagedExpenses.map((exp) => (
                  <tr key={exp.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono text-slate-600">{exp.expense_date}</td>
                    <td className="py-3 px-4 font-semibold text-slate-800">{exp.event_name}</td>
                    <td className="py-3 px-4 text-slate-700">{exp.category}</td>
                    <td className="py-3 px-4 text-slate-700 max-w-xs truncate" title={exp.description}>
                      {exp.description}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      {formatINR(exp.amount)}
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
                        <span className="italic text-slate-700" title={exp.decision_note}>
                          "{exp.decision_note}"
                        </span>
                      ) : exp.decided_by_name ? (
                        <span>Decided by {exp.decided_by_name}</span>
                      ) : (
                        'Under review'
                      )}
                    </td>
                    <td className="py-3 px-4 text-center">
                      {exp.status === 'Pending' ? (
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            onClick={() => openEditModal(exp)}
                            className="p-1 text-slate-400 hover:text-blue-600 hover:bg-blue-50 rounded"
                            title="Edit Pending Request"
                          >
                            <Pencil size={15} />
                          </button>
                          <button
                            onClick={() => handleWithdraw(exp.id)}
                            className="p-1 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded"
                            title="Withdraw Request"
                          >
                            <Trash2 size={15} />
                          </button>
                        </div>
                      ) : (
                        <span className="text-slate-400 text-[11px]">—</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {totalPages > 1 && (
          <div className="px-6 py-3 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between text-xs text-slate-500">
            <div>
              Page {currentPage} of {totalPages} ({expenses.length} requests)
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={currentPage <= 1}
                className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50 min-h-[40px] flex items-center justify-center cursor-pointer"
              >
                Previous
              </button>
              <button
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={currentPage >= totalPages}
                className="px-3 py-1 bg-white border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-50 min-h-[40px] flex items-center justify-center cursor-pointer"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Submit / Edit Request Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl max-w-md w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-bold text-lg text-slate-800">
                {editingExpense ? 'Edit Expense Request' : 'Submit Expense Request'}
              </h3>
              <button onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-600 font-bold">✕</button>
            </div>
            <form onSubmit={handleSubmit} className="space-y-4 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Assigned Event *
                </label>
                <select
                  required
                  disabled={editingExpense !== null}
                  value={form.event_id}
                  onChange={(e) => setForm({ ...form, event_id: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-medium focus:ring-2 focus:ring-blue-500 focus:outline-none"
                >
                  {assignedEvents.map((evt) => (
                    <option key={evt.id} value={evt.id}>
                      {evt.name} ({evt.date})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Category *
                  </label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-medium focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Amount (₹) *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    max="100000000"
                    required
                    value={form.amount}
                    onChange={(e) => setForm({ ...form, amount: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                    placeholder="e.g. 15000"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Description *
                </label>
                <input
                  type="text"
                  required
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  placeholder="e.g. Extra high-output audio cabling"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Expense Date *
                </label>
                <input
                  type="date"
                  required
                  value={form.expense_date}
                  onChange={(e) => setForm({ ...form, expense_date: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono focus:ring-2 focus:ring-blue-500 focus:outline-none"
                />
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
                  {isSubmitting ? 'Submitting...' : editingExpense ? 'Save Changes' : 'Submit Request'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
