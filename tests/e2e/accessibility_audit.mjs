import puppeteer from 'puppeteer-core';
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
import path from 'path';

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const FRONTEND_URL = 'http://127.0.0.1:5173';
const BACKEND_URL = 'http://127.0.0.1:8000';
const PYTHON_PATH = path.resolve('backend/venv/Scripts/python.exe');
const AXE_PATH = path.resolve('frontend/node_modules/axe-core/axe.min.js');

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

async function runAxeOnPage(page, contextName, viewportName) {
  try {
    // Inject axe-core
    const axeSource = fs.readFileSync(AXE_PATH, 'utf8');
    await page.evaluate(axeSource);

    // Run axe (WCAG 2.0/2.1 A/AA + best-practice; no rules disabled)
    const results = await page.evaluate(async () => {
      return await window.axe.run({
        runOnly: {
          type: 'tag',
          values: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice']
        }
      });
    });

    const seriousOrCritical = results.violations.filter(
      (v) => v.impact === 'serious' || v.impact === 'critical'
    );
    const moderateCount = results.violations.filter((v) => v.impact === 'moderate').length;
    const minorCount = results.violations.filter((v) => v.impact === 'minor').length;

    if (seriousOrCritical.length > 0) {
      for (const sc of seriousOrCritical) {
        console.log(`    [${sc.impact.toUpperCase()}] ${sc.id}: ${sc.description} -> ${sc.nodes.map(n => n.target.join(' ')).slice(0, 3).join(' | ')}`);
      }
    }

    return {
      context: `${contextName} (${viewportName})`,
      violationsCount: results.violations.length,
      seriousCriticalCount: seriousOrCritical.length,
      moderateCount,
      minorCount,
      violations: results.violations.map(v => ({
        id: v.id,
        impact: v.impact,
        tags: v.tags,
        description: v.description,
        helpUrl: v.helpUrl,
        nodes: v.nodes.length,
        targets: v.nodes.slice(0, 5).map(n => n.target.join(' '))
      }))
    };
  } catch (err) {
    return {
      context: `${contextName} (${viewportName})`,
      error: err.message,
      violationsCount: 0,
      seriousCriticalCount: 0,
      violations: []
    };
  }
}

async function main() {
  let browser = null;
  const auditResults = [];

  try {
    await ensureServersRunning();

    console.log('[Browser] Launching Headless Chrome...');
    browser = await puppeteer.launch({
      executablePath: CHROME_PATH,
      headless: 'new',
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu']
    });

    const pageInit = await browser.newPage();
    let page = pageInit;

    const viewports = [
      { name: 'Mobile 375x812', width: 375, height: 812, isMobile: true },
      { name: 'Desktop 1366x768', width: 1366, height: 768, isMobile: false }
    ];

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

    for (const vp of viewports) {
      console.log(`\n========================================`);
      console.log(`=== AUDITING VIEWPORT: ${vp.name} ===`);
      console.log(`========================================`);
      await page.setViewport({ width: vp.width, height: vp.height, isMobile: vp.isMobile });

      // Audit Login Page
      console.log(`Auditing Login Page...`);
      await page.goto(FRONTEND_URL, { waitUntil: 'networkidle0' });
      await new Promise(r => setTimeout(r, 800));
      const loginAxe = await runAxeOnPage(page, 'Login Page', vp.name);
      auditResults.push(loginAxe);
      console.log(`  -> Serious/Critical: ${loginAxe.seriousCriticalCount} | Total: ${loginAxe.violationsCount}`);

      // Audit each role in a clean isolated page so logout/timers never interfere
      for (const roleCfg of rolesConfig) {
        console.log(`\nLogging in as ${roleCfg.role}...`);
        await page.close().catch(() => {});
        page = await browser.newPage();
        await page.setViewport({ width: vp.width, height: vp.height, isMobile: vp.isMobile });
        await page.goto(FRONTEND_URL, { waitUntil: 'networkidle0' });
        await page.waitForSelector('input[placeholder="Enter username"]', { visible: true, timeout: 10000 });
        await new Promise(r => setTimeout(r, 300));

        // Fill login credentials reliably (focus + type + verify)
        await page.click('input[placeholder="Enter username"]');
        await page.type('input[placeholder="Enter username"]', roleCfg.user, { delay: 10 });
        await page.click('input[placeholder="Enter password"]');
        await page.type('input[placeholder="Enter password"]', roleCfg.pass, { delay: 10 });

        const vals = await page.evaluate(() => ({
          u: document.querySelector('input[placeholder="Enter username"]')?.value,
          p: document.querySelector('input[placeholder="Enter password"]')?.value?.length
        }));
        if (!vals.u || !vals.p) {
          // Fallback: set native React value directly if focus dropped
          await page.evaluate((u, p) => {
            const setVal = (el, val) => {
              const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
              setter.call(el, val);
              el.dispatchEvent(new Event('input', { bubbles: true }));
              el.dispatchEvent(new Event('change', { bubbles: true }));
            };
            const uEl = document.querySelector('input[placeholder="Enter username"]');
            const pEl = document.querySelector('input[placeholder="Enter password"]');
            if (uEl) setVal(uEl, u);
            if (pEl) setVal(pEl, p);
          }, roleCfg.user, roleCfg.pass);
        }

        const loginRespPromise = page.waitForResponse(
          r => r.url().includes('/api/login'),
          { timeout: 10000 }
        ).catch(() => null);
        const submitBtn = await page.$('button[type="submit"]');
        if (submitBtn) await submitBtn.click();
        const loginResp = await loginRespPromise;
        try {
          await page.waitForSelector('aside', { timeout: 15000 });
        } catch (e) {
          const bodyTxt = await page.evaluate(() => document.body.innerText);
          throw new Error(`Login failed for ${roleCfg.role} (vals=${JSON.stringify(vals)}, loginStatus=${loginResp ? loginResp.status() : 'no-req'}): ${bodyTxt.slice(0, 300)}`);
        }
        await new Promise(r => setTimeout(r, 800));

        // Navigate tabs
        for (const tabId of roleCfg.tabs) {
          process.stdout.write(`  - Auditing tab [${tabId}]... `);
          // If mobile, open sidebar drawer if needed
          if (vp.isMobile) {
            const menuBtn = await page.$('button[aria-label="Open menu"], button[aria-label="Toggle navigation menu"]');
            if (menuBtn) {
              await menuBtn.click();
              await new Promise(r => setTimeout(r, 300));
            }
          }

          // Click sidebar button via data-tab
          const clicked = await page.evaluate((tid) => {
            const btn = document.querySelector(`button[data-tab="${tid}"]`);
            if (btn) {
              btn.click();
              return true;
            }
            const btns = Array.from(document.querySelectorAll('nav button, aside button'));
            for (const b of btns) {
              const text = (b.textContent || '').trim().toLowerCase();
              if (text === tid.toLowerCase() || text.includes(tid.toLowerCase())) {
                b.click();
                return true;
              }
            }
            return false;
          }, tabId);

          if (!clicked) {
            console.log(`WARNING: Tab button [${tabId}] not clicked!`);
          }

          await new Promise(r => setTimeout(r, 800));
          const axeRes = await runAxeOnPage(page, `${roleCfg.role} - ${tabId}`, vp.name);
          auditResults.push(axeRes);
          console.log(`Serious/Critical: ${axeRes.seriousCriticalCount} (Total: ${axeRes.violationsCount})`);
        }

        // Audit Open Dialogs under Admin role
        if (roleCfg.role === 'Admin') {
          console.log(`\n--- Auditing Open Dialogs for Admin (${vp.name}) ---`);

          const dialogsToTest = [
            {
              name: 'Change Password Dialog',
              tab: 'dashboard',
              open: async () => {
                return await page.evaluate(() => {
                  const pwBtn = document.querySelector('button[title="Change your password"], button[aria-label="Change your password"]');
                  if (pwBtn) { pwBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const cancelBtn = document.querySelector('button[aria-label="Close dialog"]') || Array.from(document.querySelectorAll('button')).find(b => (b.textContent || '').trim().toLowerCase() === 'cancel');
                  if (cancelBtn) cancelBtn.click();
                });
              }
            },
            {
              name: 'Edit Event Form Panel',
              tab: 'events',
              open: async () => {
                return await page.evaluate(() => {
                  const editBtn = document.querySelector('button[aria-label="Edit event"], button[title="Edit"]');
                  if (editBtn) { editBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const closeBtn = document.querySelector('button[aria-label="Close edit event panel"]');
                  if (closeBtn) closeBtn.click();
                });
              }
            },
            {
              name: 'Event Details Dialog',
              tab: 'events',
              open: async () => {
                return await page.evaluate(() => {
                  const detBtn = document.querySelector('button[aria-label="View details"], button[title="View details"]');
                  if (detBtn) { detBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const cancelBtn = document.querySelector('button[aria-label="Close event details"]') || Array.from(document.querySelectorAll('button')).find(b => (b.textContent || '').trim() === 'Close');
                  if (cancelBtn) cancelBtn.click();
                });
              }
            },
            {
              name: 'Add Expense Dialog',
              tab: 'budget',
              open: async () => {
                return await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const addBtn = btns.find(b => (b.textContent || '').includes('Add Expense'));
                  if (addBtn) { addBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const cancelBtn = btns.find(b => (b.textContent || '').trim() === 'Cancel' || (b.textContent || '').includes('✕'));
                  if (cancelBtn) cancelBtn.click();
                });
              }
            },
            {
              name: 'Add Sponsor Dialog',
              tab: 'sponsors',
              open: async () => {
                return await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const addBtn = btns.find(b => (b.textContent || '').includes('Add Sponsor') || (b.textContent || '').includes('Register Sponsor'));
                  if (addBtn) { addBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const cancelBtn = btns.find(b => (b.textContent || '').trim() === 'Cancel' || (b.textContent || '').includes('✕'));
                  if (cancelBtn) cancelBtn.click();
                });
              }
            },
            {
              name: 'Add Vendor Dialog',
              tab: 'vendors',
              open: async () => {
                return await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const addBtn = btns.find(b => (b.textContent || '').includes('Add Vendor') || (b.textContent || '').includes('New Vendor'));
                  if (addBtn) { addBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const cancelBtn = btns.find(b => (b.textContent || '').trim() === 'Cancel' || (b.textContent || '').includes('✕'));
                  if (cancelBtn) cancelBtn.click();
                });
              }
            },
            {
              name: 'Edit Session Dialog',
              tab: 'scheduling',
              open: async () => {
                return await page.evaluate(() => {
                  const editBtn = document.querySelector('button[aria-label="Edit scheduled event"], button[title="Edit scheduled event"]');
                  if (editBtn) { editBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const closeBtn = document.querySelector('button[aria-label="Close dialog"]') || Array.from(document.querySelectorAll('button')).find(b => (b.textContent || '').trim() === 'Cancel');
                  if (closeBtn) closeBtn.click();
                });
              }
            },
            {
              name: 'Add User Dialog',
              tab: 'users',
              open: async () => {
                return await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const addBtn = btns.find(b => (b.textContent || '').includes('Add User') || (b.textContent || '').includes('Create User'));
                  if (addBtn) { addBtn.click(); return true; }
                  return false;
                });
              },
              close: async () => {
                await page.evaluate(() => {
                  const btns = Array.from(document.querySelectorAll('button'));
                  const cancelBtn = btns.find(b => (b.textContent || '').trim() === 'Cancel' || (b.textContent || '').includes('✕'));
                  if (cancelBtn) cancelBtn.click();
                });
              }
            }
          ];

          for (const diag of dialogsToTest) {
            if (vp.isMobile) {
              const menuBtn = await page.$('button[aria-label="Open menu"], button[aria-label="Toggle navigation menu"]');
              if (menuBtn) {
                await menuBtn.click();
                await new Promise(r => setTimeout(r, 300));
              }
            }
            await page.evaluate((tid) => {
              const btn = document.querySelector(`button[data-tab="${tid}"]`);
              if (btn) btn.click();
            }, diag.tab);
            await new Promise(r => setTimeout(r, 700));

            // Open dialog
            const opened = await diag.open();
            await new Promise(r => setTimeout(r, 600));

            if (opened) {
              process.stdout.write(`  - Auditing Dialog [${diag.name}]... `);
              const axeRes = await runAxeOnPage(page, `Dialog - ${diag.name}`, vp.name);
              auditResults.push(axeRes);
              console.log(`Serious/Critical: ${axeRes.seriousCriticalCount} (Total: ${axeRes.violationsCount})`);
              await diag.close();
              await new Promise(r => setTimeout(r, 400));
            } else {
              console.log(`  - Note: Dialog trigger for [${diag.name}] not found in DOM`);
            }
          }
        }

        // Logout properly via logout button or storage clear + reload
        await page.evaluate(() => {
          const logoutBtn = document.querySelector('button[title="Log out of EventSphere"]');
          if (logoutBtn) logoutBtn.click();
          localStorage.clear();
          sessionStorage.clear();
        });
        await new Promise(r => setTimeout(r, 400));
      }
    }

    // Write output reports
    const reportPath = path.resolve('docs/accessibility_report.json');
    fs.mkdirSync(path.dirname(reportPath), { recursive: true });
    fs.writeFileSync(reportPath, JSON.stringify(auditResults, null, 2), 'utf8');
    console.log(`\n[Accessibility Audit] JSON Report saved to: ${reportPath}`);

    const totalSeriousCritical = auditResults.reduce((acc, r) => acc + (r.seriousCriticalCount || 0), 0);
    const totalModerate = auditResults.reduce((acc, r) => acc + (r.moderateCount || 0), 0);
    const totalMinor = auditResults.reduce((acc, r) => acc + (r.minorCount || 0), 0);
    const ruleSummary = {};
    for (const r of auditResults) {
      for (const v of (r.violations || [])) {
        if (!ruleSummary[v.id]) {
          ruleSummary[v.id] = { impact: v.impact, contexts: 0, nodes: 0, description: v.description };
        }
        ruleSummary[v.id].contexts += 1;
        ruleSummary[v.id].nodes += (v.nodes || 1);
      }
    }
    console.log(`\n[Summary] Total views/dialogs checked: ${auditResults.length}`);
    console.log(`[Summary] Total Serious / Critical Violations: ${totalSeriousCritical}`);
    console.log(`[Summary] Total Moderate Violations: ${totalModerate}, Minor Violations: ${totalMinor}`);
    console.log('[Summary] Findings by rule:', JSON.stringify(ruleSummary, null, 2));

  } catch (err) {
    console.error('[Error] Accessibility audit error:', err);
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    await cleanupServers();
  }
}

main();
