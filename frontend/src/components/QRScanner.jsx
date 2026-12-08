import React, { useEffect, useRef, useState } from 'react';
import { Html5Qrcode } from 'html5-qrcode';
import { Camera, CameraOff, Upload, AlertCircle } from 'lucide-react';

export default function QRScanner({ onScan, onClose }) {
  const [errorMessage, setErrorMessage] = useState(null);
  const scannerRef = useRef(null);
  const lastScanRef = useRef({ text: '', time: 0 });
  const fileInputRef = useRef(null);
  const elementIdRef = useRef(`qr-scanner-box-${Math.random().toString(36).substring(2, 9)}`);

  const stopCamera = async () => {
    if (scannerRef.current) {
      try {
        const state = scannerRef.current.getState();
        // 2 is SCANNING, 3 is PAUSED
        if (state === 2 || state === 3) {
          await scannerRef.current.stop();
        }
        scannerRef.current.clear();
      } catch (err) {
        // Safe to ignore if already stopped
      }
    }
  };

  const handleStop = async () => {
    await stopCamera();
    if (onClose) onClose();
  };

  useEffect(() => {
    let isMounted = true;
    const scanner = new Html5Qrcode(elementIdRef.current);
    scannerRef.current = scanner;

    const startScanning = async () => {
      const config = {
        fps: 10,
        qrbox: { width: 220, height: 220 },
      };

      const handleSuccess = async (decodedText) => {
        const now = Date.now();
        if (
          lastScanRef.current.text === decodedText &&
          now - lastScanRef.current.time < 3000
        ) {
          return; // Ignore repeated reads of the same code for 3 seconds
        }
        lastScanRef.current = { text: decodedText, time: now };

        // Stop camera on successful scan
        await stopCamera();
        if (onScan) {
          onScan(decodedText);
        }
      };

      try {
        // Prefer back camera
        try {
          await scanner.start(
            { facingMode: 'environment' },
            config,
            handleSuccess,
            () => {}
          );
        } catch (envErr) {
          // Fallback to front camera or default camera
          await scanner.start(
            { facingMode: 'user' },
            config,
            handleSuccess,
            () => {}
          );
        }
        if (isMounted) {
          setErrorMessage(null);
        }
      } catch (err) {
        if (isMounted) {
          setErrorMessage(
            'Camera access was blocked or no camera was found. Allow camera access in the browser, or enter the ticket ID instead.'
          );
        }
      }
    };

    // Small delay to ensure DOM element is mounted
    const timer = setTimeout(() => {
      startScanning();
    }, 50);

    return () => {
      isMounted = false;
      clearTimeout(timer);
      stopCamera();
    };
  }, []);

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      setErrorMessage(null);
      await stopCamera();
      const decodedText = await scannerRef.current.scanFile(file, false);
      if (decodedText) {
        const now = Date.now();
        lastScanRef.current = { text: decodedText, time: now };
        if (onScan) {
          onScan(decodedText);
        }
      }
    } catch (err) {
      console.error('File scan error:', err);
      setErrorMessage('Could not decode a valid QR code from the uploaded image. Please try another image or enter the ticket ID.');
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  return (
    <div className="bg-slate-50 p-4 rounded-xl border border-slate-300 shadow-sm space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <Camera size={18} className="text-blue-600" />
          <span>Camera Scanner</span>
        </div>
        <button
          type="button"
          onClick={handleStop}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-200 hover:bg-slate-300 text-slate-700 text-xs font-semibold rounded-lg transition-colors cursor-pointer"
        >
          <CameraOff size={14} />
          Stop camera
        </button>
      </div>

      {errorMessage && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs font-medium rounded-lg flex items-start gap-2">
          <AlertCircle size={16} className="shrink-0 mt-0.5 text-red-600" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Frame for camera */}
      <div className="relative w-full max-w-[280px] mx-auto overflow-hidden rounded-xl bg-black border-2 border-slate-300 shadow-inner">
        <div id={elementIdRef.current} className="w-full" />
      </div>

      <div className="flex items-center justify-between pt-2 border-t border-slate-200 text-xs text-slate-500">
        <span>Point camera at ticket QR code</span>
        <div>
          <input
            type="file"
            ref={fileInputRef}
            accept="image/*"
            className="hidden"
            onChange={handleFileUpload}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800 font-semibold cursor-pointer"
          >
            <Upload size={13} />
            Upload QR image
          </button>
        </div>
      </div>
    </div>
  );
}
