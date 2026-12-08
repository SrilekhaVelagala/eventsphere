import { API_BASE_URL } from '../config';
import React, { useState, useEffect } from 'react';
import { apiFetch, errText } from '../utils/api';
import {
  Users,
  UserPlus,
  Edit2,
  KeyRound,
  UserCheck,
  UserX,
  Trash2,
  AlertTriangle,
  CheckCircle,
  X,
  Search,
  Building,
  Mail,
  Shield
} from 'lucide-react';

const API_USERS = `${API_BASE_URL}/api/users`;
const API_VENDORS = `${API_BASE_URL}/api/vendors`;

export default function UserManagement({ token, currentUser, onSessionExpired }) {
  const [users, setUsers] = useState([]);
  const [vendors, setVendors] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  // Modals state
  const [showAddModal, setShowAddModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showResetModal, setShowResetModal] = useState(false);
  const [modalError, setModalError] = useState('');
  const [modalLoading, setModalLoading] = useState(false);

  // Form states
  const [addForm, setAddForm] = useState({
    name: '',
    username: '',
    email: '',
    role: 'Attendee',
    vendor_id: '',
    password: ''
  });

  const [editForm, setEditForm] = useState({
    id: null,
    name: '',
    email: '',
    role: 'Attendee',
    vendor_id: '',
    is_active: true
  });

  const [resetForm, setResetForm] = useState({
    id: null,
    username: '',
    password: ''
  });

  // Fetch users and vendors
  const fetchUsers = async () => {
    if (!token) {
      setIsLoading(false);
      return;
    }
    setError('');
    setIsLoading(true);
    try {
      const res = await apiFetch(API_USERS, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });
      const data = await res.json();
      if (!res.ok) {
        setError(errText(data.detail, 'Failed to fetch users.'));
      } else {
        setUsers(data);
      }
    } catch (err) {
      setError('Unable to connect to server. Please ensure backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  const fetchVendors = async () => {
    try {
      const res = await apiFetch(API_VENDORS);
      const data = await res.json();
      if (res.ok && Array.isArray(data)) {
        setVendors(data);
      }
    } catch {
      // non-blocking
    }
  };

  useEffect(() => {
    fetchUsers();
    fetchVendors();
  }, [token]);

  // Flash success message
  const triggerSuccess = (msg) => {
    setSuccess(msg);
    setTimeout(() => setSuccess(''), 4000);
  };

  // Add User handler
  const handleAddSubmit = async (e) => {
    e.preventDefault();
    setModalError('');
    setModalLoading(true);

    const payload = {
      name: addForm.name.trim(),
      username: addForm.username.trim().toLowerCase(),
      email: addForm.email.trim(),
      role: addForm.role,
      password: addForm.password,
      vendor_id: addForm.role === 'Vendor' && addForm.vendor_id ? parseInt(addForm.vendor_id) : null
    };

    try {
      const res = await apiFetch(API_USERS, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) {
        setModalError(errText(data.detail, 'Failed to create user.'));
        return;
      }

      setShowAddModal(false);
      setAddForm({
        name: '',
        username: '',
        email: '',
        role: 'Attendee',
        vendor_id: '',
        password: ''
      });
      triggerSuccess(`User "${data.username}" created successfully.`);
      fetchUsers();
    } catch (err) {
      setModalError('Network error while creating user.');
    } finally {
      setModalLoading(false);
    }
  };

  // Edit User handler
  const openEditModal = (u) => {
    setModalError('');
    setEditForm({
      id: u.id,
      name: u.name || '',
      email: u.email || '',
      role: u.role || 'Attendee',
      vendor_id: u.vendor_id ? String(u.vendor_id) : '',
      is_active: u.is_active ?? true
    });
    setShowEditModal(true);
  };

  const handleEditSubmit = async (e) => {
    e.preventDefault();
    setModalError('');
    setModalLoading(true);

    const payload = {
      name: editForm.name.trim(),
      email: editForm.email.trim(),
      role: editForm.role,
      vendor_id: editForm.role === 'Vendor' && editForm.vendor_id ? parseInt(editForm.vendor_id) : null,
      is_active: editForm.is_active
    };

    try {
      const res = await apiFetch(`${API_USERS}/${editForm.id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) {
        setModalError(errText(data.detail, 'Failed to update user.'));
        return;
      }

      setShowEditModal(false);
      triggerSuccess(`User "${data.username}" updated successfully.`);
      fetchUsers();
    } catch (err) {
      setModalError('Network error while updating user.');
    } finally {
      setModalLoading(false);
    }
  };

  // Toggle user active / disabled status
  const handleToggleStatus = async (u) => {
    setError('');
    const newStatus = !u.is_active;
    try {
      const res = await apiFetch(`${API_USERS}/${u.id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ is_active: newStatus })
      });
      const data = await res.json();
      if (!res.ok) {
        setError(errText(data.detail, 'Failed to update status.'));
        return;
      }
      triggerSuccess(`User "${u.username}" is now ${newStatus ? 'Active' : 'Disabled'}.`);
      fetchUsers();
    } catch (err) {
      setError('Network error while updating status.');
    }
  };

  // Reset Password handler
  const openResetModal = (u) => {
    setModalError('');
    setResetForm({
      id: u.id,
      username: u.username,
      password: ''
    });
    setShowResetModal(true);
  };

  const handleResetSubmit = async (e) => {
    e.preventDefault();
    setModalError('');
    setModalLoading(true);

    try {
      const res = await apiFetch(`${API_USERS}/${resetForm.id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ password: resetForm.password })
      });
      const data = await res.json();
      if (!res.ok) {
        setModalError(errText(data.detail, 'Failed to reset password.'));
        return;
      }

      setShowResetModal(false);
      triggerSuccess(`Password for "${data.username}" has been reset.`);
    } catch (err) {
      setModalError('Network error while resetting password.');
    } finally {
      setModalLoading(false);
    }
  };

  // Filtered users
  const filteredUsers = users.filter((u) => {
    const q = searchQuery.toLowerCase();
    return (
      u.name?.toLowerCase().includes(q) ||
      u.username?.toLowerCase().includes(q) ||
      u.email?.toLowerCase().includes(q) ||
      u.role?.toLowerCase().includes(q) ||
      u.vendor_name?.toLowerCase().includes(q)
    );
  });

  const getRoleBadge = (role) => {
    switch (role) {
      case 'Admin':
        return <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-purple-100 text-purple-700">Admin</span>;
      case 'Organizer':
        return <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-100 text-blue-700">Organizer</span>;
      case 'Vendor':
        return <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-700">Vendor</span>;
      case 'Attendee':
        return <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-700">Attendee</span>;
      default:
        return <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700">{role}</span>;
    }
  };

  if (!token) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center max-w-lg mx-auto shadow-sm">
        <Shield size={44} className="mx-auto text-blue-600 mb-3" />
        <h3 className="text-xl font-bold text-slate-800 mb-2">Admin Session Required</h3>
        <p className="text-base text-slate-500 mb-6">
          Security token is not available in the current memory state. Please log in again to manage system users.
        </p>
        {onSessionExpired && (
          <button
            onClick={onSessionExpired}
            className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg text-base shadow-sm transition-colors"
          >
            Sign In Again
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Users size={26} className="text-blue-600" />
            <span>User Management</span>
          </h1>
          <p className="text-base text-slate-600 mt-0.5">
            Create, configure roles, and manage access permissions for all users
          </p>
        </div>

        <button
          onClick={() => {
            setModalError('');
            setShowAddModal(true);
          }}
          className="bg-blue-600 hover:bg-blue-700 text-white font-medium px-4 py-2.5 rounded-lg flex items-center gap-2 text-base shadow-sm transition-colors shrink-0"
        >
          <UserPlus size={18} />
          <span>Add User</span>
        </button>
      </div>

      {/* Alerts */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-xl flex items-center gap-3 shadow-2xs">
          <AlertTriangle size={20} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-base font-medium rounded-xl flex items-center gap-3 shadow-2xs">
          <CheckCircle size={20} className="shrink-0 text-emerald-600" />
          <span>{success}</span>
        </div>
      )}

      {/* Search and Table Container */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {/* Search Toolbar */}
        <div className="p-4 border-b border-slate-200 bg-slate-50/50 flex items-center justify-between">
          <div className="relative w-full max-w-sm">
            <Search size={18} className="absolute left-3.5 top-3 text-slate-400" />
            <input
              aria-label="Search users"
              type="text"
              placeholder="Search by name, username, email, role..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-3.5 py-2 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
            />
          </div>
          <div className="text-sm font-medium text-slate-500">
            Total Users: <span className="font-semibold text-slate-800">{filteredUsers.length}</span>
          </div>
        </div>

        {/* Users Table */}
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Users table">
          <table className="w-full text-left border-collapse text-base">
            <thead className="bg-[#f8fafc] text-slate-600 font-semibold border-b border-slate-200 text-sm">
              <tr>
                <th className="px-6 py-3.5">Name</th>
                <th className="px-6 py-3.5">Username</th>
                <th className="px-6 py-3.5">Email</th>
                <th className="px-6 py-3.5">Role</th>
                <th className="px-6 py-3.5">Linked Vendor</th>
                <th className="px-6 py-3.5">Status</th>
                <th className="px-6 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                <tr>
                  <td colSpan={7} className="px-6 py-8 text-center text-slate-400">
                    Loading users...
                  </td>
                </tr>
              ) : filteredUsers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-8 text-center text-slate-400">
                    No users found matching your search.
                  </td>
                </tr>
              ) : (
                filteredUsers.map((u) => {
                  const isSelf = currentUser && (currentUser.id === u.id || currentUser.username === u.username);
                  return (
                    <tr key={u.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="px-6 py-4 font-semibold text-slate-800">
                        {u.name}
                        {isSelf && (
                          <span className="ml-2 px-2 py-0.5 text-[11px] font-semibold bg-blue-50 text-blue-600 rounded-md border border-blue-200">
                            You
                          </span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-slate-600 font-mono text-sm">{u.username}</td>
                      <td className="px-6 py-4 text-slate-600">{u.email || '—'}</td>
                      <td className="px-6 py-4">{getRoleBadge(u.role)}</td>
                      <td className="px-6 py-4 text-slate-600">
                        {u.vendor_name ? (
                          <span className="inline-flex items-center gap-1.5 text-slate-700 font-medium">
                            <Building size={15} className="text-slate-400" />
                            {u.vendor_name}
                          </span>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="px-6 py-4">
                        {u.is_active ? (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                            Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                            Disabled
                          </span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {/* Edit Button */}
                          <button
                            onClick={() => openEditModal(u)}
                            className="p-1.5 text-slate-500 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                            title="Edit User"
                          >
                            <Edit2 size={16} />
                          </button>

                          {/* Toggle Active / Disabled Button */}
                          <button
                            onClick={() => handleToggleStatus(u)}
                            disabled={isSelf && u.is_active}
                            className={`p-1.5 rounded-lg transition-colors ${
                              isSelf && u.is_active
                                ? 'text-slate-300 cursor-not-allowed'
                                : u.is_active
                                ? 'text-slate-500 hover:text-rose-600 hover:bg-rose-50'
                                : 'text-slate-500 hover:text-emerald-600 hover:bg-emerald-50'
                            }`}
                            title={
                              isSelf && u.is_active
                                ? 'Cannot disable your own admin account'
                                : u.is_active
                                ? 'Disable User'
                                : 'Enable User'
                            }
                          >
                            {u.is_active ? <UserX size={16} /> : <UserCheck size={16} />}
                          </button>

                          {/* Reset Password Button */}
                          <button
                            onClick={() => openResetModal(u)}
                            className="p-1.5 text-slate-500 hover:text-amber-600 hover:bg-amber-50 rounded-lg transition-colors"
                            title="Reset Password"
                          >
                            <KeyRound size={16} />
                          </button>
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

      {/* Add User Modal */}
      {showAddModal && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-50 overflow-y-auto">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 shadow-xl border border-slate-200 my-8">
            <div className="flex justify-between items-center mb-5">
              <h3 className="text-xl font-bold text-slate-800">Add New User</h3>
              <button
                type="button"
                aria-label="Close dialog"
                onClick={() => setShowAddModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X size={20} />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0" />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleAddSubmit} className="space-y-4">
              <div>
                <label htmlFor="usr-add-name" className="block text-sm font-semibold text-slate-700 mb-1">
                  Full Name <span className="text-red-500">*</span>
                </label>
                <input
                  id="usr-add-name"
                  aria-label="Full Name"
                  type="text"
                  required
                  value={addForm.name}
                  onChange={(e) => setAddForm({ ...addForm, name: e.target.value })}
                  placeholder="e.g. John Doe"
                  className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="usr-add-username" className="block text-sm font-semibold text-slate-700 mb-1">
                    Username <span className="text-red-500">*</span>
                  </label>
                  <input
                    id="usr-add-username"
                    aria-label="Username"
                    type="text"
                    required
                    value={addForm.username}
                    onChange={(e) => setAddForm({ ...addForm, username: e.target.value })}
                    placeholder="e.g. jdoe"
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                </div>

                <div>
                  <label htmlFor="usr-add-email" className="block text-sm font-semibold text-slate-700 mb-1">
                    Email Address <span className="text-red-500">*</span>
                  </label>
                  <input
                    id="usr-add-email"
                    aria-label="Email Address"
                    type="email"
                    required
                    value={addForm.email}
                    onChange={(e) => setAddForm({ ...addForm, email: e.target.value })}
                    placeholder="user@example.com"
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="usr-add-role" className="block text-sm font-semibold text-slate-700 mb-1">
                    Role <span className="text-red-500">*</span>
                  </label>
                  <select
                    id="usr-add-role"
                    aria-label="Role"
                    value={addForm.role}
                    onChange={(e) => setAddForm({ ...addForm, role: e.target.value })}
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 bg-white"
                  >
                    <option value="Admin">Admin</option>
                    <option value="Organizer">Organizer</option>
                    <option value="Vendor">Vendor</option>
                    <option value="Attendee">Attendee</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="usr-add-password" className="block text-sm font-semibold text-slate-700 mb-1">
                    Password (min. 6 chars)
                  </label>
                  <input
                    id="usr-add-password"
                    aria-label="Password"
                    type="password"
                    value={addForm.password}
                    onChange={(e) => setAddForm({ ...addForm, password: e.target.value })}
                    placeholder="••••••••"
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                  <p className="mt-1 text-xs text-slate-600">
                    Leave empty to use the default password (EventSphere@123). The user must change it at first login.
                  </p>
                </div>
              </div>

              {/* Vendor selector shown only if role is Vendor */}
              {addForm.role === 'Vendor' && (
                <div>
                  <label htmlFor="usr-add-vendor" className="block text-sm font-semibold text-slate-700 mb-1">
                    Linked Vendor Company <span className="text-red-500">*</span>
                  </label>
                  <select
                    id="usr-add-vendor"
                    aria-label="Linked Vendor Company"
                    required
                    value={addForm.vendor_id}
                    onChange={(e) => setAddForm({ ...addForm, vendor_id: e.target.value })}
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 bg-white"
                  >
                    <option value="">Select a vendor...</option>
                    {vendors.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.company_name} ({v.service_category})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 border border-slate-200 text-slate-600 hover:bg-slate-50 font-medium rounded-lg text-sm transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={modalLoading}
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium rounded-lg text-sm shadow-sm transition-colors"
                >
                  {modalLoading ? 'Creating...' : 'Create User'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit User Modal */}
      {showEditModal && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-50 overflow-y-auto">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 shadow-xl border border-slate-200 my-8">
            <div className="flex justify-between items-center mb-5">
              <h3 className="text-xl font-bold text-slate-800">Edit User</h3>
              <button
                onClick={() => setShowEditModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X size={20} />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0" />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleEditSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Full Name <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={editForm.name}
                  onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                  className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Email Address <span className="text-red-500">*</span>
                </label>
                <input
                  type="email"
                  required
                  value={editForm.email}
                  onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                  className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Role <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={editForm.role}
                    onChange={(e) => setEditForm({ ...editForm, role: e.target.value })}
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 bg-white"
                  >
                    <option value="Admin">Admin</option>
                    <option value="Organizer">Organizer</option>
                    <option value="Vendor">Vendor</option>
                    <option value="Attendee">Attendee</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Account Status
                  </label>
                  <select
                    value={editForm.is_active ? 'active' : 'disabled'}
                    onChange={(e) => setEditForm({ ...editForm, is_active: e.target.value === 'active' })}
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 bg-white"
                  >
                    <option value="active">Active</option>
                    <option value="disabled">Disabled</option>
                  </select>
                </div>
              </div>

              {/* Vendor selector shown only if role is Vendor */}
              {editForm.role === 'Vendor' && (
                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-1">
                    Linked Vendor Company <span className="text-red-500">*</span>
                  </label>
                  <select
                    required
                    value={editForm.vendor_id}
                    onChange={(e) => setEditForm({ ...editForm, vendor_id: e.target.value })}
                    className="w-full px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 bg-white"
                  >
                    <option value="">Select a vendor...</option>
                    {vendors.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.company_name} ({v.service_category})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowEditModal(false)}
                  className="px-4 py-2 border border-slate-200 text-slate-600 hover:bg-slate-50 font-medium rounded-lg text-sm transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={modalLoading}
                  className="px-5 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium rounded-lg text-sm shadow-sm transition-colors"
                >
                  {modalLoading ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reset Password Modal */}
      {showResetModal && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-xl border border-slate-200">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-xl font-bold text-slate-800 flex items-center gap-2">
                <KeyRound size={20} className="text-amber-600" />
                <span>Reset Password</span>
              </h3>
              <button
                onClick={() => setShowResetModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X size={20} />
              </button>
            </div>

            <p className="text-sm text-slate-500 mb-4">
              Set a new password for account <span className="font-semibold text-slate-800">{resetForm.username}</span>.
            </p>

            {modalError && (
              <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0" />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleResetSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  New Password (min. 6 characters) <span className="text-red-500">*</span>
                </label>
                <div className="flex gap-2">
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={resetForm.password}
                    onChange={(e) => setResetForm({ ...resetForm, password: e.target.value })}
                    placeholder="Enter new password"
                    className="flex-1 px-3.5 py-2 text-base border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                  <button
                    type="button"
                    onClick={() => setResetForm({ ...resetForm, password: 'EventSphere@123' })}
                    className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded-lg border border-slate-300 transition-colors shrink-0"
                  >
                    Reset to default password
                  </button>
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowResetModal(false)}
                  className="px-4 py-2 border border-slate-200 text-slate-600 hover:bg-slate-50 font-medium rounded-lg text-sm transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={modalLoading}
                  className="px-5 py-2 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white font-medium rounded-lg text-sm shadow-sm transition-colors"
                >
                  {modalLoading ? 'Updating...' : 'Update Password'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
