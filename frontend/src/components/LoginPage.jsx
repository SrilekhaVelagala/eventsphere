import { API_BASE_URL } from '../config';
import { apiFetch } from '../utils/api';
import React, { useState, useEffect } from 'react';
import { AlertTriangle, CheckCircle, Lock, User, Mail, UserPlus, ArrowLeft } from 'lucide-react';
import ChangePasswordModal from './ChangePasswordModal';

const API_LOGIN = `${API_BASE_URL}/api/login`;
const API_REGISTER = `${API_BASE_URL}/api/register`;

const errText = (detail, fallback) =>
  typeof detail === 'string'
    ? detail
    : Array.isArray(detail)
    ? detail.map((d) => d.msg || JSON.stringify(d)).join(', ')
    : typeof detail === 'object' && detail?.message
    ? detail.message
    : fallback;

export default function LoginPage({ onLogin, initialMessage = '' }) {
  const [isRegistering, setIsRegistering] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(initialMessage || '');
  const [successMsg, setSuccessMsg] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [forceChangePasswordData, setForceChangePasswordData] = useState(null);

  useEffect(() => {
    if (initialMessage) {
      setError(initialMessage);
    }
  }, [initialMessage]);

  // Self registration fields
  const [regName, setRegName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regUsername, setRegUsername] = useState('');
  const [regPassword, setRegPassword] = useState('');

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await apiFetch(API_LOGIN, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: username.trim(), password }),
      });

      const data = await res.json();
      if (!res.ok) {
        setError(errText(data.detail, 'Login failed. Please check your credentials.'));
        return;
      }

      if (data.must_change_password) {
        setForceChangePasswordData(data);
        return;
      }
      onLogin(data);
    } catch (err) {
      setError('Failed to connect to backend server. Make sure the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await apiFetch(API_REGISTER, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: regName.trim(),
          email: regEmail.trim(),
          username: regUsername.trim(),
          password: regPassword,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setError(errText(data.detail, 'Registration failed. Please check your details.'));
        return;
      }

      // Success: return to login view with green success banner
      setIsRegistering(false);
      setUsername(data.username || regUsername);
      setPassword('');
      setRegName('');
      setRegEmail('');
      setRegUsername('');
      setRegPassword('');
      setSuccessMsg('Account created successfully! Please sign in with your credentials.');
    } catch (err) {
      setError('Failed to connect to backend server. Make sure the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#f4f7fe] flex flex-col justify-center items-center p-4">
      {forceChangePasswordData ? (
        <ChangePasswordModal
          isScreen
          token={forceChangePasswordData.token}
          initialCurrentPassword={password}
          onSuccess={(changeResult) => {
            onLogin({
              ...forceChangePasswordData,
              ...changeResult,
              token: forceChangePasswordData.token || changeResult.token,
              must_change_password: false,
            });
          }}
          onClose={() => {
            setForceChangePasswordData(null);
            setPassword('');
          }}
        />
      ) : (
        <main className="w-full max-w-md bg-white rounded-xl border border-slate-200 shadow-sm p-8">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">
            Event<span className="text-blue-600">Sphere</span>
          </h1>
          <p className="text-base text-slate-500 mt-1">
            {isRegistering ? 'Create your attendee account' : 'Sign in to access your dashboard'}
          </p>
        </div>

        {error && (
          <div className="mb-6 p-3.5 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-lg flex items-center gap-2">
            <AlertTriangle size={18} className="shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {successMsg && !isRegistering && (
          <div className="mb-6 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 text-base font-medium rounded-lg flex items-center gap-2">
            <CheckCircle size={18} className="shrink-0 text-emerald-600" />
            <span>{successMsg}</span>
          </div>
        )}

        {!isRegistering ? (
          /* Login Form */
          <form onSubmit={handleLoginSubmit} className="space-y-4">
            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Username
              </label>
              <div className="relative">
                <User className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => {
                    setUsername(e.target.value);
                    if (successMsg) setSuccessMsg('');
                  }}
                  placeholder="Enter username"
                  className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                />
              </div>
            </div>

            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (successMsg) setSuccessMsg('');
                  }}
                  placeholder="Enter password"
                  className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full mt-2 py-3 px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium text-base rounded-lg transition-colors shadow-sm"
            >
              {isLoading ? 'Signing In...' : 'Sign In'}
            </button>

            <div className="pt-4 text-center border-t border-slate-100">
              <button
                type="button"
                onClick={() => {
                  setIsRegistering(true);
                  setError('');
                  setSuccessMsg('');
                }}
                className="text-base text-blue-600 hover:text-blue-700 font-semibold inline-flex items-center justify-center gap-1.5 transition-colors min-h-[40px] cursor-pointer"
              >
                <UserPlus size={16} />
                <span>Create an attendee account</span>
              </button>
            </div>
          </form>
        ) : (
          /* Sign-Up Form */
          <form onSubmit={handleRegisterSubmit} className="space-y-4">
            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Full Name <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <User className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input
                  type="text"
                  required
                  value={regName}
                  onChange={(e) => setRegName(e.target.value)}
                  placeholder="Enter full name"
                  className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
                />
              </div>
            </div>

            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Email Address <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <Mail className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input
                  type="email"
                  required
                  value={regEmail}
                  onChange={(e) => setRegEmail(e.target.value)}
                  placeholder="Enter email address"
                  className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
                />
              </div>
            </div>

            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Username <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <User className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input
                  type="text"
                  required
                  value={regUsername}
                  onChange={(e) => setRegUsername(e.target.value)}
                  placeholder="Choose a username"
                  className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
                />
              </div>
            </div>

            <div>
              <label className="block text-base font-semibold text-slate-700 mb-1.5">
                Password (min. 6 characters) <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <Lock className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input
                  type="password"
                  required
                  minLength={6}
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                  placeholder="Create a password"
                  className="w-full pl-10 pr-3.5 py-2.5 text-base bg-white rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 text-slate-800 min-h-[40px]"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full mt-2 py-3 px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium text-base rounded-lg transition-colors shadow-sm min-h-[40px] cursor-pointer"
            >
              {isLoading ? 'Creating Account...' : 'Sign Up as Attendee'}
            </button>

            <div className="pt-4 text-center border-t border-slate-100">
              <button
                type="button"
                onClick={() => {
                  setIsRegistering(false);
                  setError('');
                }}
                className="text-base text-slate-600 hover:text-slate-800 font-semibold inline-flex items-center justify-center gap-1.5 transition-colors min-h-[40px] cursor-pointer"
              >
                <ArrowLeft size={16} />
                <span>Back to Sign In</span>
              </button>
            </div>
          </form>
        )}
        </main>
      )}
    </div>
  );
}
