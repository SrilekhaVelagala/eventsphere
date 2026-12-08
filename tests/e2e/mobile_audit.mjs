import puppeteer from 'puppeteer-core';
import { spawn } from 'child_process';
import http from 'http';

import path from 'path';

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const FRONTEND_URL = 'http://127.0.0.1:5173';
const BACKEND_URL = 'http://127.0.0.1:8000';
const PYTHON_PATH = path.resolve('backend/venv/Scripts/python.exe');

function checkHttp(url) {
  return new Promise((resolve) => {
    const req = http.get(url, (res) => {
      resolve(res.statusCode >= 200 && res.statusCode < 500);
    });
    req.on('error', () => resolve(false));
    req.setTimeout(2000, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForServer(url, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (await checkHttp(url)) return true;
    await new Promise((r) => setTimeout(r, 500));
  }
  return false;
}

let backendProc = null;
let frontendProc = null;

async function ensureServersRunning() {
  const backendUp = await checkHttp(`${BACKEND_URL}/api/health`);
  if (!backendUp) {
    console.log('[Setup] Starting backend server with EVENTSPHERE_DB=e2e.db...');
    backendProc = spawn(PYTHON_PATH, ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000'], {
      cwd: path.resolve('backend'),
      env: { ...process.env, EVENTSPHERE_DB: path.resolve('backend/e2e.db') },
      stdio: 'ignore'
    });
    const ready = await waitForServer(`${BACKEND_URL}/api/health`);
    if (!ready) throw new Error('Backend failed to start');
  } else {
    console.log('[Setup] Backend already running at 127.0.0.1:8000');
  }

  const frontendUp = await checkHttp(FRONTEND_URL);
  if (!frontendUp) {
    console.log('[Setup] Starting frontend dev server...');
    frontendProc = spawn('npm.cmd', ['run', 'dev', '--', '--host', '127.0.0.1', '--port', '5173'], {
      cwd: path.resolve('frontend'),
      shell: true,
      stdio: 'ignore'
    });
    const ready = await waitForServer(FRONTEND_URL);
    if (!ready) throw new Error('Frontend failed to start');
  } else {
    console.log('[Setup] Frontend already running at 127.0.0.1:5173');
  }
}

async function cleanupServers() {
  if (frontendProc) frontendProc.kill();
  if (backendProc) backendProc.kill();
}

async function auditCurrentPage(page, contextName) {
  return await page.evaluate((context) => {
    const findings = [];
    const viewportWidth = window.innerWidth; // 375

    // 1. Check page horizontal overflow
    const docScrollWidth = document.documentElement.scrollWidth;
    const docClientWidth = document.documentElement.clientWidth;
    if (docScrollWidth > docClientWidth + 1) {
      findings.push({
        context,
        type: 'PAGE_HORIZONTAL_OVERFLOW',
        detail: `document.scrollWidth (${docScrollWidth}px) exceeds clientWidth (${docClientWidth}px)`
      });
    }

    // 2. Elements wider than viewport
    const all = document.querySelectorAll('*');
    for (const el of all) {
      if (['HTML', 'BODY', 'SVG', 'PATH', 'G', 'DEFS', 'HEAD', 'SCRIPT', 'STYLE'].includes(el.tagName)) continue;
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const style = window.getComputedStyle(el);
        if (style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0') {
          if (rect.width > viewportWidth + 1.5) {
            // Check if element is inside an intended horizontal scroll container
            let p = el.parentElement;
            let insideScroll = false;
            while (p && p !== document.body) {
              const pStyle = window.getComputedStyle(p);
              if (['auto', 'scroll'].includes(pStyle.overflowX) || ['auto', 'scroll'].includes(pStyle.overflow)) {
                insideScroll = true;
                break;
              }
              p = p.parentElement;
            }
            if (!insideScroll) {
              findings.push({
                context,
                type: 'ELEMENT_WIDER_THAN_VIEWPORT',
                detail: `<${el.tagName.toLowerCase()} class="${(el.className || '').toString().slice(0, 50)}"> width ${Math.round(rect.width)}px > ${viewportWidth}px`
              });
            }
          }
        }
      }
    }

    // 3. Tables inside scrollable containers
    const tables = document.querySelectorAll('table');
    for (const table of tables) {
      let p = table.parentElement;
      let insideScroll = false;
      while (p && p !== document.body) {
        const pStyle = window.getComputedStyle(p);
        if (['auto', 'scroll'].includes(pStyle.overflowX) || ['auto', 'scroll'].includes(pStyle.overflow)) {
          insideScroll = true;
          break;
        }
        p = p.parentElement;
      }
      if (!insideScroll) {
        findings.push({
          context,
          type: 'UNSCROLLABLE_TABLE',
          detail: `Table <table class="${(table.className || '').toString().slice(0, 50)}"> is not inside an overflow-x auto/scroll container`
        });
      }
    }

    // 4. Inputs with font size below 16px
    const inputs = document.querySelectorAll('input, select, textarea');
    for (const inp of inputs) {
      if (inp.type === 'hidden') continue;
      const rect = inp.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const style = window.getComputedStyle(inp);
        if (style.display !== 'none' && style.visibility !== 'hidden') {
          const fs = parseFloat(style.fontSize);
          if (fs < 15.5) {
            findings.push({
              context,
              type: 'INPUT_FONT_SIZE_BELOW_16PX',
              detail: `<${inp.tagName.toLowerCase()} name="${inp.name || ''}" placeholder="${inp.placeholder || ''}"> font-size: ${fs}px (< 16px)`
            });
          }
        }
      }
    }

    // 5. Buttons or links shorter than 40px
    const buttons = document.querySelectorAll('button, a[href], [role="button"]');
    for (const btn of buttons) {
      const rect = btn.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const style = window.getComputedStyle(btn);
        if (style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0') {
          if (rect.height < 39.5) {
            findings.push({
              context,
              type: 'BUTTON_HEIGHT_BELOW_40PX',
              detail: `<${btn.tagName.toLowerCase()} class="${(btn.className || '').toString().slice(0, 50)}"> height: ${Math.round(rect.height)}px (< 40px), text: "${btn.innerText?.trim()?.slice(0, 25)}"`
            });
          }
        }
      }
    }

    return findings;
  }, contextName);
}

async function runMobileAudit() {
  console.log('====================================================');
  console.log('  EventSphere 375x812 Strict Mobile Audit Suite     ');
  console.log('====================================================');

  await ensureServersRunning();

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu']
  });

  const allFindings = [];

  try {
    const page = await browser.newPage();
    await page.setViewport({
      width: 375,
      height: 812,
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true
    });

    // 1. Audit Login Page
    console.log('\n[1/5] Auditing Login Page (Unauthenticated)...');
    await page.goto(FRONTEND_URL, { waitUntil: 'networkidle0' });
    await new Promise((r) => setTimeout(r, 1000));
    const loginFindings = await auditCurrentPage(page, 'LoginPage');
    allFindings.push(...loginFindings);
    console.log(`  LoginPage findings: ${loginFindings.length}`);

    // Roles and tabs to test
    const rolesConfig = [
      {
        role: 'Admin',
        user: 'admin',
        pass: 'admin123',
        tabs: [
          'dashboard', 'analytics', 'events', 'scheduling', 'venues',
          'resources', 'registration', 'tickets', 'attendance', 'vendors',
          'budget', 'sponsors', 'notifications', 'reports', 'optimization',
          'forecasting', 'users', 'system'
        ]
      },
      {
        role: 'Organizer',
        user: 'organizer',
        pass: 'org123',
        tabs: [
          'dashboard', 'analytics', 'events', 'scheduling', 'venues',
          'resources', 'registration', 'tickets', 'attendance', 'vendors',
          'budget', 'sponsors', 'notifications', 'reports', 'optimization',
          'forecasting'
        ]
      },
      {
        role: 'Vendor',
        user: 'vendor',
        pass: 'vendor123',
        tabs: ['dashboard', 'events', 'vendor-expenses', 'vendors', 'notifications']
      },
      {
        role: 'Attendee',
        user: 'attendee',
        pass: 'att123',
        tabs: ['dashboard', 'events', 'venues', 'registration', 'tickets', 'notifications']
      }
    ];

    for (let rIdx = 0; rIdx < rolesConfig.length; rIdx++) {
      const config = rolesConfig[rIdx];
      console.log(`\n[${rIdx + 2}/5] Auditing Role: ${config.role} (${config.tabs.length} views)...`);

      // Ensure logged out first
      await page.goto(FRONTEND_URL, { waitUntil: 'networkidle0' });
      await new Promise((r) => setTimeout(r, 500));

      // Fill login form
      await page.waitForSelector('input[name="username"], input[type="text"]', { timeout: 5000 });
      const userInputs = await page.$$('input[name="username"], input[type="text"]');
      await userInputs[0].click({ clickCount: 3 });
      await userInputs[0].type(config.user);

      const passInputs = await page.$$('input[type="password"]');
      await passInputs[0].click({ clickCount: 3 });
      await passInputs[0].type(config.pass);

      const submitBtn = await page.$('button[type="submit"]');
      await submitBtn.click();
      await page.waitForNavigation({ waitUntil: 'networkidle0' }).catch(() => {});
      await new Promise((r) => setTimeout(r, 1000));

      // Test each tab
      for (const tabId of config.tabs) {
        process.stdout.write(`  - Auditing tab: ${tabId}... `);

        // Switch tab via mobile drawer or direct React state trigger
        await page.evaluate((targetTab) => {
          // Find sidebar button matching targetTab or trigger react state
          const buttons = Array.from(document.querySelectorAll('nav button'));
          const target = buttons.find((b) => {
            const text = (b.innerText || '').toLowerCase();
            return text.includes(targetTab.replace('-', ' ')) || text.includes(targetTab);
          });
          if (target) {
            target.click();
          } else {
            // Open mobile menu if needed
            const menuBtn = document.querySelector('button[aria-label="Open navigation menu"]');
            if (menuBtn) menuBtn.click();
          }
        }, tabId);

        await new Promise((r) => setTimeout(r, 1200));

        // Audit current view
        const tabFindings = await auditCurrentPage(page, `${config.role}:${tabId}`);
        allFindings.push(...tabFindings);
        console.log(`${tabFindings.length === 0 ? 'OK (0 findings)' : `FAIL (${tabFindings.length} findings)`}`);
        if (tabFindings.length > 0) {
          tabFindings.forEach((f) => console.log(`     * [${f.type}] ${f.detail}`));
        }
      }

      // If Admin, also audit Change Password Modal
      if (config.role === 'Admin') {
        process.stdout.write('  - Auditing Change Password Modal... ');
        await page.evaluate(() => {
          // Click password button in header if present or set state
          const buttons = Array.from(document.querySelectorAll('button'));
          const pwBtn = buttons.find((b) => (b.innerText || '').includes('Password'));
          if (pwBtn) pwBtn.click();
        });
        await new Promise((r) => setTimeout(r, 800));
        const modalFindings = await auditCurrentPage(page, 'Admin:ChangePasswordModal');
        allFindings.push(...modalFindings);
        console.log(`${modalFindings.length === 0 ? 'OK (0 findings)' : `FAIL (${modalFindings.length} findings)`}`);
        if (modalFindings.length > 0) {
          modalFindings.forEach((f) => console.log(`     * [${f.type}] ${f.detail}`));
        }

        // Close modal
        await page.evaluate(() => {
          const cancelBtn = Array.from(document.querySelectorAll('button')).find((b) => (b.innerText || '').includes('Cancel'));
          if (cancelBtn) cancelBtn.click();
        });
        await new Promise((r) => setTimeout(r, 500));
      }

      // Logout
      await page.evaluate(() => {
        const logoutBtn = Array.from(document.querySelectorAll('button')).find((b) => (b.innerText || '').includes('Log out'));
        if (logoutBtn) logoutBtn.click();
      });
      await new Promise((r) => setTimeout(r, 800));
    }

  } finally {
    await browser.close();
    await cleanupServers();
  }

  console.log('\n====================================================');
  console.log('              MOBILE AUDIT REPORT SUMMARY           ');
  console.log('====================================================');
  console.log(`Total Findings across all pages and roles: ${allFindings.length}`);
  if (allFindings.length === 0) {
    console.log('SUCCESS: All pages and roles fully compliant with 375x812 mobile requirements!');
  } else {
    console.log('FINDINGS DETAILS:');
    allFindings.forEach((f, idx) => {
      console.log(`${idx + 1}. [${f.context}] [${f.type}] ${f.detail}`);
    });
  }
  console.log('====================================================\n');

  if (allFindings.length > 0) {
    process.exit(1);
  }
}

runMobileAudit().catch((err) => {
  console.error('Fatal audit error:', err);
  cleanupServers();
  process.exit(1);
});
