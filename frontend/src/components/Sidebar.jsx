import React from 'react';
import { 
  LayoutDashboard, 
  TrendingUp,
  CalendarDays, 
  CalendarClock,
  MapPin, 
  Box, 
  UserPlus, 
  Ticket, 
  UserCheck, 
  Truck, 
  BarChart3, 
  Users, 
  Building,
  Settings,
  Wallet,
  Award,
  Bell,
  Receipt,
  Cpu,
  LineChart,
  Server,
  X
} from 'lucide-react';

export default function Sidebar({ activeTab, setActiveTab, user, isOpen = false, onClose }) {
  const role = user?.role || 'Admin';

  const allMenuItems = [
    { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
    { id: 'analytics', label: 'Analytics', icon: TrendingUp },
    { id: 'events', label: 'Events', icon: CalendarDays },
    { id: 'scheduling', label: 'Scheduling', icon: CalendarClock },
    { id: 'venues', label: 'Venues', icon: MapPin },
    { id: 'resources', label: 'Resources', icon: Box },
    { id: 'registration', label: 'Registration', icon: UserPlus },
    { id: 'tickets', label: 'Tickets', icon: Ticket },
    { id: 'attendance', label: 'Attendance', icon: UserCheck },
    { id: 'vendors', label: 'Vendors', icon: Truck },
    { id: 'budget', label: 'Budget', icon: Wallet },
    { id: 'sponsors', label: 'Sponsors', icon: Award },
    { id: 'notifications', label: 'Notifications', icon: Bell },
    { id: 'reports', label: 'Reports', icon: BarChart3 },
    { id: 'optimization', label: 'Optimization', icon: Cpu },
    { id: 'forecasting', label: 'Forecasting', icon: LineChart },
    { id: 'users', label: 'Users', icon: Users },
    { id: 'system', label: 'System', icon: Server },
  ];

  // Role-specific navigation:
  // - Admin: All items including Users and System
  // - Organizer: Overview, Analytics, Events, Scheduling, Venues, Resources, Registration, Tickets, Attendance, Vendors, Budget, Sponsors, Notifications, Reports, Optimization, Forecasting (NO Users, NO System)
  // - Vendor: Overview, My Events, Expense Requests, My Profile, Notifications (NO Analytics)
  // - Attendee: Overview, Events, Venues, My Registrations, My Tickets, Notifications (NO Analytics)
  let menuItems = [];
  if (role === 'Vendor') {
    menuItems = [
      { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
      { id: 'events', label: 'My Events', icon: CalendarDays },
      { id: 'vendor-expenses', label: 'Expense Requests', icon: Receipt },
      { id: 'vendors', label: 'My Profile', icon: Building },
      { id: 'notifications', label: 'Notifications', icon: Bell },
    ];
  } else if (role === 'Attendee') {
    menuItems = [
      { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
      { id: 'events', label: 'Events', icon: CalendarDays },
      { id: 'venues', label: 'Venues', icon: MapPin },
      { id: 'registration', label: 'My Registrations', icon: UserPlus },
      { id: 'tickets', label: 'My Tickets', icon: Ticket },
      { id: 'notifications', label: 'Notifications', icon: Bell },
    ];
  } else if (role === 'Organizer') {
    menuItems = allMenuItems.filter((item) => item.id !== 'users' && item.id !== 'system');
  } else {
    // Admin
    menuItems = allMenuItems;
  }

  return (
    <aside
      className={`fixed lg:static inset-y-0 left-0 z-50 w-64 bg-[#0b1f3a] text-slate-300 flex flex-col h-screen border-r border-[#0b1f3a] shrink-0 select-none transform transition-transform duration-300 ease-in-out shadow-2xl lg:shadow-none ${
        isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
      }`}
    >
      {/* Brand Header */}
      <div className="p-5 sm:p-6 flex items-center justify-between border-b border-white/10">
        <div className="flex items-center gap-3">
          <div className="bg-blue-600 p-2.5 rounded-lg text-white shadow-sm">
            <CalendarDays size={22} />
          </div>
          <div>
            <span className="text-xl font-bold tracking-tight">
              <span className="text-white">Event</span>
              <span className="text-blue-400">Sphere</span>
            </span>
          </div>
        </div>
        <button
          onClick={onClose}
          className="lg:hidden p-2 text-slate-400 hover:text-white rounded-lg hover:bg-white/10 cursor-pointer min-h-[40px] min-w-[40px] flex items-center justify-center transition-colors"
          title="Close navigation"
          aria-label="Close navigation"
        >
          <X size={20} />
        </button>
      </div>

      {/* Nav Menu Items */}
      <nav className="flex-1 px-3 py-4 sm:py-6 space-y-1 overflow-y-auto">
        {menuItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              data-tab={item.id}
              onClick={() => {
                setActiveTab(item.id);
                if (onClose) onClose();
              }}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg font-medium text-base tracking-wide transition-colors cursor-pointer min-h-[44px] ${
                isActive 
                  ? 'bg-blue-600 text-white shadow-sm' 
                  : 'text-slate-300 hover:bg-white/10'
              }`}
            >
              <Icon size={19} className="shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* User Role Badge in sidebar footer */}
      <div className="px-5 py-3 border-t border-white/10 flex items-center justify-between text-xs text-slate-400">
        <span>Signed in as</span>
        <span className="px-2 py-0.5 rounded-full font-semibold bg-white/10 text-blue-300 uppercase tracking-wider text-[11px]">
          {role}
        </span>
      </div>

      {/* Bottom Settings Link */}
      <div className="p-4 border-t border-white/10">
        <button
          onClick={() => {
            alert('EventSphere Enterprise • Version 2.0');
            if (onClose) onClose();
          }}
          className="w-full flex items-center gap-3 px-4 py-2.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 text-base font-medium transition-colors cursor-pointer min-h-[40px]"
        >
          <Settings size={18} className="shrink-0" />
          <span>Settings</span>
        </button>
      </div>
    </aside>
  );
}
