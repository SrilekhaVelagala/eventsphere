import { API_BASE_URL } from '../config';
import React, { useState, useEffect, useRef } from 'react';
import { 
  Ticket, 
  Search, 
  Download, 
  Printer, 
  CheckCircle, 
  AlertCircle, 
  ShieldCheck, 
  QrCode, 
  Calendar, 
  MapPin, 
  Clock, 
  User, 
  XCircle 
} from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';
import { apiFetch, errText } from '../utils/api';

const API_ATTENDEES = `${API_BASE_URL}/api/attendees`;
const API_VERIFY = `${API_BASE_URL}/api/tickets/verify`;

export default function TicketsView({ user, selectedTicketInit = null, initialTicketId = null, onClearInitialTicket }) {
  const [tickets, setTickets] = useState([]);
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // Ticket verification panel state
  const [verifyId, setVerifyId] = useState('');
  const [isVerifying, setIsVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState(null);

  const ticketCardRef = useRef(null);

  const fetchTickets = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await apiFetch(API_ATTENDEES);
      if (!res.ok) throw new Error('Failed to load tickets');
      const data = await res.json();
      setTickets(data);

      if (selectedTicketInit) {
        setSelectedTicket(selectedTicketInit);
      } else if (data.length > 0 && !selectedTicket) {
        // If attendee, pick their ticket, else first ticket
        if (user?.role === 'Attendee' && user?.email) {
          const myT = data.find(t => t.email.toLowerCase() === user.email.toLowerCase());
          setSelectedTicket(myT || data[0]);
        } else {
          setSelectedTicket(data[0]);
        }
      }
    } catch (err) {
      setError('Could not connect to backend server.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchTickets();
  }, [selectedTicketInit, initialTicketId]);

  useEffect(() => {
    const targetId = initialTicketId || (selectedTicketInit?.ticket_id || selectedTicketInit?.id);
    if (targetId && tickets.length > 0) {
      const found = tickets.find(t => t.ticket_id === targetId || String(t.id) === String(targetId));
      if (found) setSelectedTicket(found);
    }
  }, [initialTicketId, selectedTicketInit, tickets]);

  const handleVerifyTicket = async (e) => {
    e.preventDefault();
    if (!verifyId.trim()) return;
    setIsVerifying(true);
    setVerifyResult(null);

    try {
      const res = await apiFetch(`${API_VERIFY}/${verifyId.trim()}`);
      const data = await res.json();
      if (!res.ok) {
        setVerifyResult({
          valid: false,
          message: errText(data.detail, 'Invalid ticket. No registration found.')
        });
      } else {
        setVerifyResult(data);
      }
    } catch (err) {
      setVerifyResult({
        valid: false,
        message: 'Network error verifying ticket.'
      });
    } finally {
      setIsVerifying(false);
    }
  };

  const handleDownloadQR = () => {
    if (!selectedTicket) return;
    const svg = document.getElementById('ticket-qr-svg');
    if (!svg) return;

    const svgData = new XMLSerializer().serializeToString(svg);
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    const img = new Image();
    img.onload = () => {
      canvas.width = 300;
      canvas.height = 300;
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, 300, 300);
      ctx.drawImage(img, 20, 20, 260, 260);
      const pngFile = canvas.toDataURL('image/png');
      const downloadLink = document.createElement('a');
      downloadLink.download = `EventSphere-Ticket-${selectedTicket.ticket_id}.png`;
      downloadLink.href = pngFile;
      downloadLink.click();
    };
    img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgData)));
  };

  const handlePrint = () => {
    window.print();
  };

  const filteredTickets = tickets.filter(t => {
    if (user?.role === 'Attendee' && user?.email) {
      if (t.email.toLowerCase() !== user.email.toLowerCase()) return false;
    }
    const q = searchTerm.toLowerCase();
    return (
      (t.full_name && t.full_name.toLowerCase().includes(q)) ||
      (t.ticket_id && t.ticket_id.toLowerCase().includes(q)) ||
      (t.event_name && t.event_name.toLowerCase().includes(q))
    );
  });

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Print CSS styles */}
      <style>{`
        @media print {
          body * {
            visibility: hidden;
          }
          #printable-ticket, #printable-ticket * {
            visibility: visible;
          }
          #printable-ticket {
            position: absolute;
            left: 50%;
            top: 50px;
            transform: translateX(-50%);
            width: 500px;
            box-shadow: none !important;
            border: 2px solid #000 !important;
          }
        }
      `}</style>

      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0b1f3a]">Digital Tickets & Verification</h1>
        <p className="text-base text-slate-700 mt-1">View digital passes, download QR verification barcodes, and check ticket authenticity.</p>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-base font-medium rounded-xl flex items-center gap-2">
          <AlertCircle size={18} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* 3-Column / Main Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Tickets List */}
        <div className="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <h2 className="text-lg font-bold text-[#0b1f3a] flex items-center gap-2">
              <Ticket size={18} className="text-blue-600" />
              <span>{user?.role === 'Attendee' ? 'My Tickets' : 'Issued Tickets'}</span>
            </h2>
            <span className="text-xs font-semibold px-2 py-0.5 bg-slate-100 text-slate-600 rounded-full">
              {filteredTickets.length}
            </span>
          </div>

          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3.5 top-3 text-slate-400" size={16} />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search by ticket ID, name..."
              className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          </div>

          {/* Tickets List */}
          <div className="space-y-2 max-h-[560px] overflow-y-auto pr-1">
            {filteredTickets.length === 0 ? (
              <div className="py-12 text-center text-slate-600 text-sm">
                No tickets found.
              </div>
            ) : (
              filteredTickets.map(t => {
                const isSelected = selectedTicket?.id === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => setSelectedTicket(t)}
                    className={`w-full text-left p-3.5 rounded-lg border transition-all ${
                      isSelected
                        ? 'border-blue-600 bg-blue-50/50 shadow-xs'
                        : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-sm text-blue-600">{t.ticket_id}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                        t.status === 'Confirmed' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                      }`}>
                        {t.status}
                      </span>
                    </div>
                    <div className="font-semibold text-slate-900 text-base mt-1 truncate">{t.full_name}</div>
                    <div className="text-xs text-slate-500 truncate mt-0.5">{t.event_name}</div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Center Column: Ticket Card Display */}
        <div className="lg:col-span-5 space-y-4">
          {selectedTicket ? (
            <div>
              {/* Ticket Card Wrapper (For Print) */}
              <div 
                id="printable-ticket"
                ref={ticketCardRef}
                className="bg-white rounded-2xl border-2 border-slate-200 shadow-md overflow-hidden"
              >
                {/* Blue Banner Header */}
                <div className="bg-[#0b1f3a] text-white p-5 flex items-center justify-between border-b-2 border-blue-600">
                  <div className="flex items-center gap-2.5">
                    <Ticket className="text-blue-400" size={24} />
                    <div>
                      <div className="text-xs uppercase tracking-widest text-blue-300 font-bold">EventSphere</div>
                      <div className="text-lg font-bold">Digital Event Ticket</div>
                    </div>
                  </div>
                  <div className="font-mono text-sm px-2.5 py-1 bg-white/10 rounded border border-white/20 font-bold">
                    {selectedTicket.ticket_id}
                  </div>
                </div>

                {/* Status Strip */}
                <div className={`py-1.5 px-6 text-center text-xs font-bold uppercase tracking-wider ${
                  selectedTicket.status === 'Confirmed'
                    ? 'bg-emerald-800 text-white'
                    : 'bg-red-700 text-white'
                }`}>
                  {selectedTicket.status === 'Confirmed' ? 'Registration Confirmed • Genuine Pass' : 'Registration Cancelled • Void'}
                </div>

                {/* Ticket Body */}
                <div className="p-6 space-y-5">
                  {/* Event & Attendee Info */}
                  <div>
                    <div className="text-xs text-slate-600 uppercase tracking-wider font-semibold">Event</div>
                    <h3 className="text-xl font-bold text-slate-900 mt-0.5">{selectedTicket.event_name}</h3>
                  </div>

                  <div className="grid grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                    <div>
                      <div className="text-xs text-slate-600 uppercase tracking-wider font-semibold">Attendee</div>
                      <div className="text-base font-bold text-slate-800 mt-0.5">{selectedTicket.full_name}</div>
                      <div className="text-xs text-slate-500">{selectedTicket.email}</div>
                    </div>
                    <div>
                      <div className="text-xs text-slate-600 uppercase tracking-wider font-semibold">Category</div>
                      <div className="mt-1">
                        <span className="inline-block px-2.5 py-0.5 text-xs font-bold rounded bg-blue-100 text-blue-700">
                          {selectedTicket.category} Pass
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                    <div>
                      <div className="text-xs text-slate-600 uppercase tracking-wider font-semibold">Date & Time</div>
                      <div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedTicket.event_date}</div>
                      <div className="text-xs text-slate-500">{selectedTicket.event_time || '09:00 - 17:00'}</div>
                    </div>
                    <div>
                      <div className="text-xs text-slate-600 uppercase tracking-wider font-semibold">Venue</div>
                      <div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedTicket.event_venue || 'Main Hall'}</div>
                    </div>
                  </div>

                  {/* QR Code Section */}
                  <div className="pt-4 border-t border-slate-100 flex flex-col items-center justify-center">
                    <div className="p-3 bg-white border border-slate-200 rounded-xl shadow-xs">
                      <QRCodeSVG
                        id="ticket-qr-svg"
                        role="img"
                        aria-label="Ticket QR Code"
                        value={selectedTicket.ticket_id}
                        size={135}
                        level="H"
                        includeMargin={true}
                      />
                    </div>
                    <span className="font-mono text-xs font-semibold text-slate-500 mt-2">
                      Scan at venue entrance
                    </span>
                  </div>
                </div>

                {/* Card Footer Barcode accent */}
                <div className="bg-slate-50 p-3 text-center border-t border-slate-200 text-xs text-slate-600">
                  EventSphere Digital Pass System • Non-Transferable
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-3 mt-4">
                <button
                  onClick={handleDownloadQR}
                  className="flex-1 py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm rounded-lg transition-colors flex items-center justify-center gap-2 shadow-xs"
                >
                  <Download size={16} />
                  <span>Download Ticket (PNG)</span>
                </button>
                <button
                  onClick={handlePrint}
                  className="py-2.5 px-5 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 font-semibold text-sm rounded-lg transition-colors flex items-center justify-center gap-2 shadow-xs"
                >
                  <Printer size={16} />
                  <span>Print Ticket</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-12 text-center text-slate-600">
              Select a ticket from the left panel to preview.
            </div>
          )}
        </div>

        {/* Right Column: Ticket Verification Tool */}
        <div className="lg:col-span-3 space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
            <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
              <ShieldCheck size={20} className="text-blue-600" />
              <h2 className="text-lg font-bold text-[#0b1f3a]">Ticket Verification</h2>
            </div>

            <p className="text-sm text-slate-700">
              Verify the authenticity and validity of any attendee ticket in real-time.
            </p>

            <form onSubmit={handleVerifyTicket} className="space-y-3">
              <div>
                <label className="block text-sm font-semibold text-slate-700 mb-1">
                  Ticket ID
                </label>
                <input
                  type="text"
                  value={verifyId}
                  onChange={(e) => setVerifyId(e.target.value)}
                  placeholder="Enter Ticket ID (e.g. EVT1001)"
                  className="w-full px-3.5 py-2.5 text-base font-mono rounded-lg border border-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500 uppercase"
                />
              </div>
              <button
                type="submit"
                disabled={isVerifying || !verifyId.trim()}
                className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-sm rounded-lg transition-colors shadow-xs"
              >
                {isVerifying ? 'Checking...' : 'Verify Ticket'}
              </button>
            </form>

            {/* Verification Result Display */}
            {verifyResult && (
              <div className="mt-4 pt-4 border-t border-slate-100">
                {verifyResult.valid ? (
                  /* Green Valid Panel */
                  <div className="p-4 bg-green-50 border border-green-200 rounded-xl space-y-3 text-sm">
                    <div className="flex items-center gap-2 text-green-800 font-bold text-base">
                      <CheckCircle size={18} className="text-emerald-700 shrink-0" />
                      <span>Ticket Valid</span>
                    </div>

                    <div className="space-y-1.5 text-slate-700">
                      <div><span className="text-slate-600 font-medium">Ticket:</span> <strong className="font-mono text-green-900">{verifyResult.ticket_id}</strong></div>
                      <div><span className="text-slate-600 font-medium">Name:</span> <strong className="text-slate-900">{verifyResult.attendee_name}</strong></div>
                      <div><span className="text-slate-600 font-medium">Event:</span> {verifyResult.event_name}</div>
                      <div><span className="text-slate-600 font-medium">Date:</span> {verifyResult.date}</div>
                      <div><span className="text-slate-600 font-medium">Category:</span> <span className="px-1.5 py-0.5 rounded bg-green-200/60 font-semibold text-green-900 text-xs">{verifyResult.category}</span></div>
                      <div><span className="text-slate-600 font-medium">Checked-in:</span> {verifyResult.checked_in ? 'Yes (Present)' : 'No'}</div>
                    </div>
                  </div>
                ) : (
                  /* Red Invalid / Cancelled Panel */
                  <div className="p-4 bg-red-50 border border-red-200 rounded-xl space-y-2 text-sm text-red-800">
                    <div className="flex items-center gap-2 font-bold text-base text-red-900">
                      <XCircle size={18} className="text-red-600 shrink-0" />
                      <span>Invalid / Cancelled</span>
                    </div>
                    <p className="text-xs text-red-700 leading-relaxed font-medium">
                      {verifyResult.message}
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
