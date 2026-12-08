import { API_BASE_URL } from '../config';
import React, { useState } from 'react';
import { Lock, KeyRound, AlertTriangle, CheckCircle, X } from 'lucide-react';
import { apiFetch, errText } from '../utils/api';

const API_CHANGE_PASSWORD = `${API_BASE_URL}/api/change-password`;

export default function ChangePasswordModal({
  isOpen = true,
  onClose,
  token,
  initialCurrentPassword = '',
  onSuccess,
  isScreen = false,
  title,
  subtitle,
}) {
  const [currentPassword, setCurrentPassword] = useState(initialCurrentPassword);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  if (!isOpen && !isScreen) return null;

  const defaultTitle = isScreen ? 'Set a new password' : 'Change Password';
  const defaultSubtitle = isScreen
    ? 'Your account requires you to set a new password before continuing.'
    : 'Enter your current password and choose a new password.';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!currentPassword) {
      setError('Current password is required.');
      return;
    }
    if (newPassword.length < 6) {
      setError('Password must be at least 6 characters.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setIsLoading(true);
    try {
      const headers = { 'Content-Type': 'application/json' };
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }

      const res = await apiFetch(API_CHANGE_PASSWORD, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setError(errText(data.detail, 'Failed to change password.'));
        return;
      }

      if (onSuccess) {
        onSuccess(data);
      }
    } catch (err) {
      setError('Failed to connect to backend server. Make sure the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  const formContent = (
    <div>
      <div className={isScreen ? 'text-center mb-6' : 'mb-5'}>
        <div className="flex justify-between items-center">
          <h2 className="text-xl font-bold text-slate-800">
            {title || defaultTitle}
          </h2>
          {!isScreen && onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close dialog"
              className="text-slate-400 hover:text-slate-600 p-2 rounded-lg min-h-[40px] min-w-[40px] flex items-center justify-center cursor-pointer transition-colors"
            >
              <X size={20} />
            </button>
          )}
        </div>
        <p className="text-sm text-slate-500 mt-1">
          {subtitle || defaultSubtitle}
        </p>
      </div>

      {error && (
        <div className="mb-4 p-3.5 bg-red-50 border border-red-200 text-red-700 text-sm font-medium rounded-lg flex items-center gap-2">
          <AlertTriangle size={16} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-semibold text-slate-700 mb-1">
            Current Password <span className="text-red-500">*</span>
          </label>
          <div className="relative">
            <Lock className="absolute left-3.5 top-3 text-slate-400" size={16} />
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter current password"
              className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-700 mb-1">
            New Password (min. 6 characters) <span className="text-red-500">*</span>
          </label>
          <div className="relative">
            <KeyRound className="absolute left-3.5 top-3 text-slate-400" size={16} />
            <input
              type="password"
              required
              minLength={6}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Enter new password"
              className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-700 mb-1">
            Confirm New Password <span className="text-red-500">*</span>
          </label>
          <div className="relative">
            <KeyRound className="absolute left-3.5 top-3 text-slate-400" size={16} />
            <input
              type="password"
              required
              minLength={6}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter new password"
              className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
            />
          </div>
        </div>

        <div className={`flex gap-3 pt-3 ${isScreen ? 'flex-col' : 'justify-end border-t border-slate-100'}`}>
          {!isScreen && onClose && (
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 border border-slate-200 text-slate-600 hover:bg-slate-50 font-medium rounded-lg text-sm transition-colors min-h-[40px] cursor-pointer"
            >
              Cancel
            </button>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium rounded-lg text-sm shadow-sm transition-colors text-center min-h-[40px] cursor-pointer"
          >
            {isLoading ? 'Updating Password...' : isScreen ? 'Set New Password & Continue' : 'Change Password'}
          </button>

          {isScreen && onClose && (
            <button
              type="button"
              onClick={onClose}
              className="mt-1 text-sm text-slate-500 hover:text-slate-700 transition-colors min-h-[40px] flex items-center justify-center cursor-pointer"
            >
              Back to Sign In
            </button>
          )}
        </div>
      </form>
    </div>
  );

  if (isScreen) {
    return (
      <div className="w-full max-w-md bg-white rounded-xl border border-slate-200 shadow-sm p-8">
        {formContent}
      </div>
    );
  }

  return (
    <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-xl border border-slate-200 max-h-[90vh] overflow-y-auto">
        {formContent}
      </div>
    </div>
  );
}
