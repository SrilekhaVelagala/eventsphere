import { API_BASE_URL } from './config';
import React, { useState, useEffect, Component, lazy, Suspense } from 'react';
import Sidebar from './components/Sidebar';
import LoginPage from './components/LoginPage';
import DashboardOverview from './components/DashboardOverview';
import EventManagement from './components/EventManagement';
import SchedulingView from './components/SchedulingView';
import VenueManagement from './components/VenueManagement';
import ResourceManagement from './components/ResourceManagement';
import RegistrationView from './components/RegistrationView';
import VendorsView from './components/VendorsView';
import UserManagement from './components/UserManagement';
import BudgetView from './components/BudgetView';
import SponsorsView from './components/SponsorsView';
import NotificationsView from './components/NotificationsView';
import VendorExpenseView from './components/VendorExpenseView';
import { LogOut, KeyRound, Bell, Menu } from 'lucide-react';
import ChangePasswordModal from './components/ChangePasswordModal';
import { apiFetch, setAuthToken, setOnUnauthorized } from './utils/api';

// Code-split heavy views using React.lazy to reduce initial bundle footprint
const TicketsView = lazy(() => import('./components/TicketsView'));
const AttendanceView = lazy(() => import('./components/AttendanceView'));
const ReportsView = lazy(() => import('./components/ReportsView'));
const AnalyticsView = lazy(() => import('./components/AnalyticsView'));
const OptimizationView = lazy(() => import('./components/OptimizationView'));
const ForecastingView = lazy(() => import('./components/ForecastingView'));
const SystemView = lazy(() => import('./components/SystemView'));

const ViewLoadingFallback = () => (
  <div className="p-8 flex items-center justify-center min-h-[300px]">
    <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
  </div>
);


// Error Boundary to prevent white screen crashes
class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#f4f7fe] flex flex-col items-center justify-center p-6 text-center">
          <div className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm max-w-md w-full">
            <div className="w-12 h-12 rounded-full bg-red-100 text-red-600 flex items-center justify-center mx-auto mb-4 font-bold text-lg">
              !
            </div>
            <h2 className="text-xl font-bold text-slate-800 mb-2">Something went wrong</h2>
            <p className="text-sm text-slate-500 mb-6 leading-relaxed">
              An unexpected error occurred in the application. Please reload to resume your session.
            </p>
            <button
              onClick={() => window.location.reload()}
              className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg text-sm shadow-sm transition-all"
            >
              Reload
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  // Token and user stored in React state ONLY
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(null);
  const [sessionMessage, setSessionMessage] = useState('');

  const [activeTab, setActiveTab] = useState('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [selectedTicketId, setSelectedTicketId] = useState(null);
  const [attendanceEventId, setAttendanceEventId] = useState(null);
  const [registerEventId, setRegisterEventId] = useState(null);
  const [showChangePasswordModal, setShowChangePasswordModal] = useState(false);
  const [changePasswordSuccessBanner, setChangePasswordSuccessBanner] = useState('');

  // Milestone 3: Notification Bell State & 60s polling
  const [unreadNotifsCount, setUnreadNotifsCount] = useState(0);
  const [latestNotifs, setLatestNotifs] = useState([]);
  const [showBellDropdown, setShowBellDropdown] = useState(false);

  // Poll notifications every 60 seconds while logged in, stop on logout
  const fetchBellNotifications = async () => {
    if (!token) return;
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/notifications/me?limit=5`);
      if (res.ok) {
        const data = await res.json();
        setUnreadNotifsCount(data.unread_count || 0);
        setLatestNotifs(data.notifications || []);
      }
    } catch (e) {
      console.error('Failed to poll notifications:', e);
    }
  };

  useEffect(() => {
    if (!token || !user) {
      setUnreadNotifsCount(0);
      setLatestNotifs([]);
      setShowBellDropdown(false);
      return;
    }

    fetchBellNotifications();
    const interval = setInterval(fetchBellNotifications, 60000);

    return () => clearInterval(interval);
  }, [token, user]);

  // Set up 401 interceptor
  useEffect(() => {
    setOnUnauthorized(() => {
      handleLogout('Session expired. Please sign in again.');
    });
  }, [token]);

  // Handle login: store token in React state
  const handleLogin = (userData) => {
    const { token: userToken, ...userWithoutToken } = userData;
    setToken(userToken || null);
    setAuthToken(userToken || null);
    setUser(userWithoutToken);
    setSessionMessage('');
    setActiveTab('dashboard');
  };

  const handleLogout = async (message = '') => {
    if (token) {
      try {
        await apiFetch(`${API_BASE_URL}/api/logout`, { method: 'POST' });
      } catch (e) {
        console.error(e);
      }
    }
    setToken(null);
    setAuthToken(null);
    setUser(null);
    setActiveTab('dashboard');
    setSelectedTicketId(null);
    setAttendanceEventId(null);
    setRegisterEventId(null);
    setSessionMessage(typeof message === 'string' ? message : '');
    try {
      localStorage.removeItem('eventsphere_user');
    } catch (e) {
      console.error(e);
    }
  };

  // Role permissions check
  const role = user?.role || 'Admin';
  const readOnly = role === 'Vendor' || role === 'Attendee';

  // Ensure current active tab is permitted for the user's role
  useEffect(() => {
    if (user) {
      if (role === 'Vendor') {
        const allowed = ['dashboard', 'events', 'vendor-expenses', 'vendors', 'notifications'];
        if (!allowed.includes(activeTab)) {
          setActiveTab('dashboard');
        }
      } else if (role === 'Attendee') {
        const allowed = ['dashboard', 'events', 'venues', 'registration', 'tickets', 'notifications'];
        if (!allowed.includes(activeTab)) {
          setActiveTab('dashboard');
        }
      } else if (role === 'Organizer') {
        if (activeTab === 'users' || activeTab === 'vendor-expenses') {
          setActiveTab('dashboard');
        }
      } else if (role === 'Admin') {
        if (activeTab === 'vendor-expenses') {
          setActiveTab('dashboard');
        }
      }
    }
  }, [user, role, activeTab]);

  if (!user) {
    return (
      <ErrorBoundary>
        <LoginPage onLogin={handleLogin} initialMessage={sessionMessage} />
      </ErrorBoundary>
    );
  }

  const userInitials = (user.username || 'User').slice(0, 2).toUpperCase();

  const getTabTitle = (tab) => {
    if (tab === 'dashboard') return 'Overview';
    if (tab === 'events') return role === 'Vendor' ? 'My Events' : 'Event Management';
    if (tab === 'scheduling') return 'Scheduling & Conflicts';
    if (tab === 'venues') return 'Venue Management';
    if (tab === 'resources') return 'Resource Management';
    if (tab === 'registration') return role === 'Attendee' ? 'My Registrations' : 'Attendee Registration';
    if (tab === 'tickets') return role === 'Attendee' ? 'My Tickets' : 'Ticket System';
    if (tab === 'attendance') return 'Attendance & Check-in';
    if (tab === 'vendors') return role === 'Vendor' ? 'My Profile' : 'Vendor Management';
    if (tab === 'budget') return 'Budget & Expense Tracking';
    if (tab === 'sponsors') return 'Sponsorship Management';
    if (tab === 'notifications') return 'Notifications & Reminders';
    if (tab === 'vendor-expenses') return 'Expense Requests';
    if (tab === 'reports') return 'Reports & Analytics';
    if (tab === 'analytics') return 'Analytics Dashboard';
    if (tab === 'users') return 'User Management';
    return 'EventSphere';
  };


  return (
    <ErrorBoundary>
      <div className="flex h-screen bg-[#f4f7fe] overflow-hidden font-sans">
        {/* Mobile Backdrop */}
        {mobileMenuOpen && (
          <div
            onClick={() => setMobileMenuOpen(false)}
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs z-30 lg:hidden transition-opacity"
            aria-label="Close menu"
          />
        )}

        {/* Navigation Sidebar */}
        <Sidebar
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          user={user}
          isOpen={mobileMenuOpen}
          onClose={() => setMobileMenuOpen(false)}
        />

        {/* Main Content Area */}
        <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
          {/* Top Header */}
          <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 lg:px-8 flex items-center justify-between shrink-0 shadow-2xs z-10">
            <div className="flex items-center gap-2 sm:gap-3 min-w-0">
              <button
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                className="lg:hidden p-2 -ml-1 text-slate-600 hover:text-blue-600 hover:bg-slate-100 rounded-lg min-h-[40px] min-w-[40px] flex items-center justify-center cursor-pointer transition-colors"
                aria-label="Toggle navigation menu"
              >
                <Menu size={22} />
              </button>
              <h2 className="text-lg sm:text-xl font-bold text-slate-800 truncate">
                {getTabTitle(activeTab)}
              </h2>
            </div>

            <div className="flex items-center gap-2 sm:gap-4 shrink-0">
              {/* Notification Bell with Badge and Dropdown */}
              <div className="relative">
                <button
                  onClick={() => setShowBellDropdown(!showBellDropdown)}
                  className="relative p-2 text-slate-600 hover:text-blue-600 hover:bg-slate-100 rounded-lg transition-colors cursor-pointer min-h-[40px] min-w-[40px] flex items-center justify-center"
                  aria-label="Notifications"
                  title="Notifications"
                >
                  <Bell size={20} />
                  {unreadNotifsCount > 0 && (
                    <span className="absolute top-1 right-1 min-w-[18px] h-[18px] bg-red-500 text-white text-[10px] font-bold rounded-full flex items-center justify-center px-1 shadow-xs animate-pulse">
                      {unreadNotifsCount > 9 ? '9+' : unreadNotifsCount}
                    </span>
                  )}
                </button>

                {/* Dropdown */}
                {showBellDropdown && (
                  <div className="absolute right-0 mt-2 w-[calc(100vw-2rem)] max-w-sm sm:w-96 bg-white rounded-xl border border-slate-200 shadow-xl py-2 z-50 animate-in fade-in slide-in-from-top-2 duration-150">
                    <div className="px-4 py-2 border-b border-slate-100 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-slate-800">Notifications</span>
                        {unreadNotifsCount > 0 && (
                          <span className="px-2 py-0.5 bg-blue-100 text-blue-700 text-[11px] font-bold rounded-full">
                            {unreadNotifsCount} new
                          </span>
                        )}
                      </div>
                      {unreadNotifsCount > 0 && (
                        <button
                          onClick={async () => {
                            try {
                              await apiFetch(`${API_BASE_URL}/api/notifications/read-all`, { method: 'PUT' });
                              setUnreadNotifsCount(0);
                              setLatestNotifs((prev) => prev.map((n) => ({ ...n, is_read: true })));
                            } catch (e) {}
                          }}
                          className="text-xs font-semibold text-blue-600 hover:text-blue-700 cursor-pointer min-h-[32px] flex items-center"
                        >
                          Mark all read
                        </button>
                      )}
                    </div>

                    <div className="max-h-72 overflow-y-auto divide-y divide-slate-50">
                      {latestNotifs.length === 0 ? (
                        <div className="py-8 text-center text-slate-400 text-xs">
                          No recent notifications.
                        </div>
                      ) : (
                        latestNotifs.map((n) => (
                          <div
                            key={n.id}
                            onClick={async () => {
                              if (!n.is_read) {
                                try {
                                  await apiFetch(`${API_BASE_URL}/api/notifications/${n.id}/read`, { method: 'PUT' });
                                  setUnreadNotifsCount((c) => Math.max(0, c - 1));
                                  setLatestNotifs((prev) =>
                                    prev.map((item) => (item.id === n.id ? { ...item, is_read: true } : item))
                                  );
                                } catch (e) {}
                              }
                              setShowBellDropdown(false);
                              setActiveTab('notifications');
                            }}
                            className={`p-3 text-xs hover:bg-slate-50 cursor-pointer transition-colors flex items-start gap-2.5 ${
                              n.is_read ? 'opacity-70' : 'bg-blue-50/20'
                            }`}
                          >
                            <div className="w-2 h-2 rounded-full mt-1.5 shrink-0 bg-blue-600" style={{ visibility: n.is_read ? 'hidden' : 'visible' }} />
                            <div className="flex-1 min-w-0">
                              <div className="font-semibold text-slate-800 truncate">{n.title || n.type}</div>
                              <p className="text-slate-600 line-clamp-2 text-[11px] mt-0.5">{n.message}</p>
                              <span className="text-[10px] text-slate-400 font-mono mt-1 block">
                                {n.created_at?.slice(0, 16)}
                              </span>
                            </div>
                          </div>
                        ))
                      )}
                    </div>

                    <div className="pt-2 px-3 border-t border-slate-100 text-center">
                      <button
                        onClick={() => {
                          setShowBellDropdown(false);
                          setActiveTab('notifications');
                        }}
                        className="w-full py-2 text-xs font-semibold text-blue-600 hover:text-blue-700 hover:bg-blue-50 rounded-lg transition-colors cursor-pointer min-h-[36px]"
                      >
                        View all notifications
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* User Pill */}
              <div className="flex items-center gap-2.5 pl-2 sm:pl-4 border-l border-slate-200">
                <div className="w-8 h-8 rounded-full bg-blue-600 text-white flex items-center justify-center font-bold text-xs tracking-wider shrink-0">
                  {userInitials}
                </div>
                <div className="hidden sm:block text-left">
                  <div className="text-sm font-semibold text-slate-700 leading-tight truncate max-w-[120px]">
                    {user.name || user.username}
                  </div>
                  <div className="text-xs text-slate-600 capitalize flex items-center gap-1.5">
                    <span>{user.role}</span>
                    {user.vendor_id && <span className="font-mono text-[10px] text-blue-600">(#{user.vendor_id})</span>}
                  </div>
                </div>
              </div>

              {/* Change Password Link / Button */}
              <button
                onClick={() => setShowChangePasswordModal(true)}
                className="flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 text-sm font-medium text-slate-600 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors border border-slate-200 hover:border-blue-200 cursor-pointer min-h-[40px]"
                title="Change your password"
                aria-label="Change your password"
              >
                <KeyRound size={16} />
                <span className="hidden sm:inline">Password</span>
              </button>

              {/* Logout Button */}
              <button
                onClick={() => handleLogout()}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-slate-600 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors border border-slate-200 hover:border-red-200 min-h-[40px] cursor-pointer"
                title="Log out of EventSphere"
              >
                <LogOut size={16} />
                <span className="hidden sm:inline">Log out</span>
              </button>
            </div>
          </header>

          {/* Page Body */}
          <main tabIndex={0} className="p-4 sm:p-6 lg:p-8 flex-1 overflow-y-auto">
            {changePasswordSuccessBanner && (
              <div className="mb-6 p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium rounded-lg flex items-center justify-between shadow-xs">
                <span>{changePasswordSuccessBanner}</span>
                <button onClick={() => setChangePasswordSuccessBanner('')} className="text-emerald-600 hover:text-emerald-800 font-bold ml-4 text-xs">✕</button>
              </div>
            )}
            {activeTab === 'dashboard' && (
              <DashboardOverview
                setActiveTab={setActiveTab}
                user={user}
                onStartCheckIn={(evtId) => {
                  setAttendanceEventId(evtId);
                  setActiveTab('attendance');
                }}
                onSelectTicket={(tId) => {
                  setSelectedTicketId(tId);
                  setActiveTab('tickets');
                }}
                onRegisterEvent={(evtId) => {
                  setRegisterEventId(evtId);
                  setActiveTab('registration');
                }}
              />
            )}

            {activeTab === 'events' && (
              <EventManagement
                readOnly={readOnly}
                user={user}
                onRegisterForEvent={(evtId) => {
                  setRegisterEventId(evtId);
                  setActiveTab('registration');
                }}
              />
            )}

            {activeTab === 'scheduling' && (
              <SchedulingView user={user} />
            )}

            {activeTab === 'venues' && (
              <VenueManagement readOnly={readOnly} user={user} />
            )}

            {activeTab === 'resources' && (
              <ResourceManagement readOnly={readOnly} user={user} />
            )}

            {activeTab === 'registration' && (
              <RegistrationView
                user={user}
                readOnly={readOnly}
                initialEventId={registerEventId}
                onViewTicket={(ticketId) => {
                  setSelectedTicketId(ticketId);
                  setActiveTab('tickets');
                }}
              />
            )}

            {activeTab === 'tickets' && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <TicketsView
                  user={user}
                  initialTicketId={selectedTicketId}
                  onClearInitialTicket={() => setSelectedTicketId(null)}
                />
              </Suspense>
            )}

            {activeTab === 'attendance' && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <AttendanceView
                  user={user}
                  initialEventId={attendanceEventId}
                  onClearInitialEvent={() => setAttendanceEventId(null)}
                />
              </Suspense>
            )}

            {activeTab === 'vendors' && (
              <VendorsView user={user} readOnly={readOnly} />
            )}

            {activeTab === 'budget' && (role === 'Admin' || role === 'Organizer') && (
              <BudgetView user={user} />
            )}

            {activeTab === 'sponsors' && (role === 'Admin' || role === 'Organizer') && (
              <SponsorsView user={user} />
            )}

            {activeTab === 'notifications' && (
              <NotificationsView user={user} />
            )}

            {activeTab === 'vendor-expenses' && role === 'Vendor' && (
              <VendorExpenseView user={user} />
            )}

            {activeTab === 'reports' && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <ReportsView user={user} />
              </Suspense>
            )}

            {activeTab === 'analytics' && (role === 'Admin' || role === 'Organizer') && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <AnalyticsView user={user} />
              </Suspense>
            )}

            {activeTab === 'optimization' && (role === 'Admin' || role === 'Organizer') && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <OptimizationView user={user} />
              </Suspense>
            )}

            {activeTab === 'forecasting' && (role === 'Admin' || role === 'Organizer') && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <ForecastingView user={user} />
              </Suspense>
            )}

            {activeTab === 'users' && role === 'Admin' && (
              <UserManagement token={token} currentUser={user} onSessionExpired={handleLogout} />
            )}

            {activeTab === 'system' && role === 'Admin' && (
              <Suspense fallback={<ViewLoadingFallback />}>
                <SystemView user={user} />
              </Suspense>
            )}

            {showChangePasswordModal && (
              <ChangePasswordModal
                isOpen={showChangePasswordModal}
                onClose={() => setShowChangePasswordModal(false)}
                token={token}
                onSuccess={() => {
                  setShowChangePasswordModal(false);
                  setChangePasswordSuccessBanner('Password changed successfully.');
                  setTimeout(() => setChangePasswordSuccessBanner(''), 4000);
                }}
              />
            )}
          </main>
        </div>
      </div>
    </ErrorBoundary>
  );
}
