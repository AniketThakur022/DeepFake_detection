/**
 * End-to-end test of the web app against a running VaaniKavach server, in real browsers.
 *
 *   node e2e/e2e.cjs <base url> <admin api key> [screenshot dir]
 *
 * Needs Playwright with Chromium (npm i -D playwright && npx playwright install chromium).
 * Two separate browser profiles act as two people's phones (Asha and Maa). The microphone is
 * fed from a bundled sample recording through Chromium's fake capture device.
 * The server must run the real models for the risk assertions to hold.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const BASE = (process.argv[2] || 'http://127.0.0.1:8000').replace(/\/$/, '');
const ADMIN_KEY = process.argv[3] || process.env.VK_ADMIN_API_KEY;
const SHOTS = process.argv[4] || path.join(__dirname, 'screenshots');
const SAMPLES = path.resolve(__dirname, '../../server/vaanikavach/assets/samples');
const PHONE = { viewport: { width: 412, height: 915 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, ignoreHTTPSErrors: true };
const problems = [];
const skipped = [];
let step = 0;

const log = (msg) => console.log(`[${String(++step).padStart(2, '0')}] ${msg}`);
const shot = async (page, name) => page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
const tid = (page, id) => page.locator(`[data-testid="${id}"]`);

function watch(page, who) {
  page.on('console', (m) => {
    if (m.type() === 'error' && !/Failed to load resource|SSL certificate error|ERR_CERT/.test(m.text())) problems.push(`${who}: console error: ${m.text()}`);
  });
  page.on('pageerror', (e) => problems.push(`${who}: page error: ${e.message}`));
}

async function phone(browser, name) {
  const ctx = await browser.newContext({ ...PHONE, permissions: ['microphone'] });
  const page = await ctx.newPage();
  watch(page, name);
  await page.goto(BASE + '/');
  await tid(page, 'onb-name').fill(name);
  await tid(page, 'onb-start').click();
  await tid(page, 'listen').waitFor();
  await page.locator('[data-testid="link-status"].on').waitFor({ timeout: 15000 });
  return page;
}

async function openPerson(page, name) {
  await tid(page, 'tab-people').click();
  await tid(page, `person-${name}`).click();
}

async function askAndAnswer(asker, answerer, answer, verdict) {
  await tid(asker, 'ask-button').click();
  await tid(answerer, 'prompt').waitFor({ timeout: 15000 });
  if (answer) {
    await tid(answerer, answer === 'yes' ? 'prompt-yes' : 'prompt-no').click();
    await tid(answerer, 'prompt-result').waitFor();
  }
  const v = tid(asker, 'ask-verdict');
  await v.waitFor({ timeout: 75000 });
  assert.equal(await v.getAttribute('data-verdict'), verdict);
  return v;
}

(async () => {
  assert.ok(ADMIN_KEY, 'pass the admin API key as the second argument');
  fs.mkdirSync(SHOTS, { recursive: true });
  const browser = await chromium.launch({
    args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
      `--use-file-for-fake-audio-capture=${path.join(SAMPLES, 'clone_en_call.wav')}`],
  });
  try {
    // ------------------------------------------------------------------ two phones
    const asha = await phone(browser, 'Asha');
    const maa = await phone(browser, 'Maa');
    log('two devices registered with keys made in the browser; both hold a live connection');
    await shot(asha, '01-check-screen');

    // ------------------------------------------------------------------ pairing with a one-time code
    await tid(asha, 'tab-people').click();
    await tid(asha, 'add-person').click();
    await tid(asha, 'show-code').click();
    const code = (await tid(asha, 'pair-code').innerText()).replace(/\D/g, '');
    assert.match(code, /^\d{8}$/);
    await shot(asha, '02-pairing-code');
    await tid(maa, 'tab-people').click();
    await tid(maa, 'add-person').click();
    await tid(maa, 'enter-code').click();
    await tid(maa, 'code-input').fill(code);
    await tid(maa, 'pair-submit').click();
    const numM = await tid(maa, 'safety-number').innerText();
    await asha.waitForFunction(() => /\d{3} \d{3}/.test(document.querySelector('[data-testid="safety-number"]')?.textContent ?? ''), null, { timeout: 15000 });
    const numA = await tid(asha, 'safety-number').innerText();
    assert.match(numA, /^\d{3} \d{3}$/);
    assert.equal(numA, numM, 'both phones must show the same safety number');
    await shot(maa, '03-safety-number');
    await tid(asha, 'safety-match').click();
    await tid(maa, 'safety-match').click();
    log(`paired with code ${code.slice(0, 2)}******; both phones computed safety number ${numA}`);

    // ------------------------------------------------------------------ ask the other phone directly
    await openPerson(asha, 'Maa');
    await tid(asha, 'ask-button').click();
    await tid(maa, 'prompt').waitFor({ timeout: 15000 });
    await shot(maa, '04-is-this-you-prompt');
    await tid(asha, 'ask-progress').waitFor();
    await asha.waitForFunction(() => /received|has the question/.test(document.querySelector('[data-testid="ask-progress"]')?.textContent ?? ''), null, { timeout: 10000 });
    await tid(maa, 'prompt-no').click();
    await tid(asha, 'ask-verdict').waitFor({ timeout: 15000 });
    assert.equal(await tid(asha, 'ask-verdict').getAttribute('data-verdict'), 'denied');
    await shot(asha, '05-denied');
    log('Maa tapped "not me": Asha\'s phone verified the signed answer and shows DENIED');

    await maa.waitForSelector('[data-testid="prompt"]', { state: 'detached', timeout: 10000 });
    await askAndAnswer(asha, maa, 'yes', 'confirmed');
    log('Maa tapped "it is me": CONFIRMED');
    await maa.waitForSelector('[data-testid="prompt"]', { state: 'detached', timeout: 10000 });

    // other direction, and a different situation (voice note)
    await openPerson(maa, 'Asha');
    await tid(maa, 'situation').selectOption('voice_note');
    await askAndAnswer(maa, asha, 'no', 'denied');
    await asha.waitForSelector('[data-testid="prompt"]', { state: 'detached', timeout: 10000 });
    log('the check works in the other direction too (voice-note question)');

    // ------------------------------------------------------------------ save Maa's voice, with consent
    assert.ok(await tid(asha, 'record-sample').isDisabled(), 'saving a voice needs the consent tick first');
    await tid(asha, 'consent').check();
    await tid(asha, 'sample-input').setInputFiles(path.join(SAMPLES, 'genuine_en_enrol.wav'));
    await tid(asha, 'voice-saved').waitFor({ timeout: 120000 });
    await shot(asha, '06-voice-saved');
    log('voiceprint of the contact stored (consent ticked; recording discarded by the server)');

    // ------------------------------------------------------------------ check a recording: a clone of that voice
    await tid(asha, 'tab-check').click();
    await tid(asha, 'file-input').setInputFiles(path.join(SAMPLES, 'clone_en_call.wav'));
    await asha.locator('.decision').waitFor({ timeout: 180000 });
    assert.equal(await asha.locator('.decision').getAttribute('data-tier'), 'high');
    assert.match(await tid(asha, 'match-line').innerText(), /Maa/);
    await shot(asha, '07-clone-detected');
    await askAndAnswer(asha, maa, 'no', 'denied');
    await asha.waitForFunction(() => /100/.test(document.querySelector('.decision .score')?.textContent ?? ''), null, { timeout: 10000 });
    await shot(asha, '08-clone-denied-by-real-person');
    log('cloned voice from an unknown number: high risk, voice matched to Maa, her phone asked, she denied, risk 100');
    await maa.waitForSelector('[data-testid="prompt"]', { state: 'detached', timeout: 10000 });

    // a genuine recording of another person: low risk, nobody to ask
    await tid(asha, 'check-again').click();
    await tid(asha, 'file-input').setInputFiles(path.join(SAMPLES, 'genuine_hi.wav'));
    await asha.locator('.decision').waitFor({ timeout: 180000 });
    assert.equal(await asha.locator('.decision').getAttribute('data-tier'), 'low');
    assert.equal(await tid(asha, 'ask-panel').count(), 0);
    log('genuine Hindi recording: low risk, no caller check offered');

    // ------------------------------------------------------------------ live listening through the microphone
    await tid(asha, 'check-again').click();
    await tid(asha, 'listen').click();
    await tid(asha, 'live-risk').waitFor({ timeout: 60000 });
    await asha.waitForTimeout(5000);
    await shot(asha, '09-listening-live');
    await tid(asha, 'stop').click();
    await asha.locator('.decision').waitFor({ timeout: 120000 });
    const liveTier = await asha.locator('.decision').getAttribute('data-tier');
    assert.equal(liveTier, 'high', 'the fake microphone plays the clone sample');
    await shot(asha, '10-live-result');
    log(`live microphone stream scored window by window; final tier: ${liveTier}`);

    // ------------------------------------------------------------------ no answer: never "confirmed"
    await openPerson(asha, 'Maa');
    const waited = Date.now();
    await askAndAnswer(asha, maa, null, 'inconclusive');
    log(`nobody tapped: after ${Math.round((Date.now() - waited) / 1000)} s the caller is treated as unverified`);
    await shot(asha, '10b-no-answer');
    await tid(maa, 'prompt-no').click();                     // Maa sees the question late and taps
    await asha.waitForFunction(() => document.querySelector('[data-testid="ask-verdict"]')?.getAttribute('data-verdict') === 'denied', null, { timeout: 15000 });
    log('a late "not me" (after the wait ended, before the question expired) still alerts the asker');
    await maa.waitForSelector('[data-testid="prompt"]', { state: 'detached', timeout: 10000 });

    // ------------------------------------------------------------------ Hindi interface, history
    await tid(asha, 'tab-settings').click();
    await tid(asha, 'lang-hi').click();
    await asha.getByText('मेरा डेटा मिटाएँ').waitFor();
    assert.ok((await asha.locator('.history li').count()) >= 5, 'history lists the checks, without audio');
    await asha.getByText('रिकॉर्डिंग जाँची').first().waitFor();
    await shot(asha, '11-settings-hindi');
    await tid(asha, 'lang-en').click();

    // ------------------------------------------------------------------ share target and installability
    // Browsers register a service worker only on localhost or on HTTPS with a certificate they trust.
    const sw = await asha.evaluate(async () => {
      const manifest = await (await fetch('/manifest.webmanifest')).json();
      const active = await Promise.race([navigator.serviceWorker.ready.then((r) => !!r.active), new Promise((res) => setTimeout(() => res(false), 10000))]);
      return { active, share: manifest.share_target?.action, icons: manifest.icons.length };
    });
    assert.ok(sw.share === '/share-target' && sw.icons >= 3, 'the manifest declares icons and a share target');
    if (sw.active) {
      await asha.reload();                                     // the service worker now controls the page
      await tid(asha, 'listen').waitFor();
      await asha.evaluate(async () => {
        const wav = await (await fetch('/samples/synthetic_hi_scam.wav')).blob();
        const form = new FormData();
        form.append('audio', new File([wav], 'voice-note.wav', { type: 'audio/wav' }));
        await fetch('/share-target', { method: 'POST', body: form, redirect: 'manual' });
        location.href = '/#/?shared=1';
        location.reload();
      });
      await asha.locator('.decision').waitFor({ timeout: 180000 });
      assert.equal(await asha.locator('.decision').getAttribute('data-tier'), 'high');
      assert.ok((await asha.locator('.chip').count()) >= 2, 'scam keywords are shown as categories');
      await shot(asha, '12-shared-voice-note');
      log('a voice note handed to the service worker share target is checked: high risk with scam keywords');
    } else {
      skipped.push('service worker / share target: this browser did not register the service worker (certificate not trusted)');
      log('SKIPPED service worker and share-target check: the service worker is not registered on this origin');
    }

    // ------------------------------------------------------------------ delete my data
    maa.on('dialog', (d) => void d.accept());
    await tid(maa, 'tab-settings').click();
    await tid(maa, 'delete-everything').click();
    await tid(maa, 'onb-name').waitFor({ timeout: 15000 });
    await tid(asha, 'tab-people').click();
    await asha.waitForFunction(() => !document.querySelector('[data-testid="person-Maa"]'), null, { timeout: 15000 });
    log('Maa deleted her data: her device is gone from the server and from Asha\'s list');

    // ------------------------------------------------------------------ fraud console
    const desk = await (await browser.newContext({ viewport: { width: 1360, height: 900 }, deviceScaleFactor: 1, ignoreHTTPSErrors: true })).newPage();
    watch(desk, 'console');
    await desk.goto(BASE + '/#/console');
    await tid(desk, 'api-key').fill('wrong-key');
    await tid(desk, 'sign-in').click();
    await desk.getByText('was not accepted').waitFor();
    await tid(desk, 'api-key').fill(ADMIN_KEY);
    await tid(desk, 'sign-in').click();
    await tid(desk, 'analyse').waitFor();

    await tid(desk, 'nav-contacts').click();
    await tid(desk, 'contact-name').fill('Rohan');
    await tid(desk, 'contact-consent').check();
    await tid(desk, 'contact-enrol').click();
    await tid(desk, 'contact-Rohan').waitFor({ timeout: 120000 });
    await desk.waitForFunction(() => document.querySelector('[data-testid="contact-name"]')?.value === '', null, { timeout: 120000 });   // enrolment finished
    for (const [tamper, human, want] of [['', 'none', 'not this device'], ['', 'not_me', 'denied'], ['forge', 'its_me', 'invalid'], ['flip', 'none', 'invalid'], ['replay', 'none', 'invalid']]) {
      await tid(desk, 'tamper').selectOption(tamper);
      await tid(desk, 'phone-human').selectOption(human);
      await desk.waitForTimeout(300);
      await tid(desk, 'verify').click();
      await desk.waitForFunction((w) => document.querySelector('[data-testid="handshake-verdict"]')?.textContent === w, want, { timeout: 10000 });
    }
    await tid(desk, 'tamper').selectOption('');
    await tid(desk, 'phone-human').selectOption('none');
    await shot(desk, '13-console-caller-check');
    log('console: simulated phone gives not-this-device / denied; forged, edited and replayed replies are all INVALID');

    await tid(desk, 'nav-analyse').click();
    await tid(desk, 'sample').selectOption('clone_en_call.wav');
    await tid(desk, 'channel').selectOption('g711a');
    await tid(desk, 'analyse').click();
    await desk.locator('.decision').waitFor({ timeout: 180000 });
    assert.equal(await desk.locator('.decision').getAttribute('data-tier'), 'high');
    assert.equal(await tid(desk, 'handshake-verdict').innerText(), 'not this device');
    await desk.locator('.chart .bar').first().hover();
    await desk.locator('.tip').waitFor();
    await shot(desk, '14-console-analysis');
    log('console: clone over G.711 is high risk; voice match triggered the simulated caller check');

    await tid(desk, 'sample').selectOption('synthetic_hi_scam.wav');
    await tid(desk, 'channel').selectOption('amr_nb');
    await tid(desk, 'analyse').click();
    await desk.getByText('money', { exact: true }).first().waitFor({ timeout: 180000 });
    assert.equal(await desk.locator('.decision').getAttribute('data-tier'), 'high');

    await tid(desk, 'nav-live').click();
    await tid(desk, 'live-start').click();
    await tid(desk, 'live-final').waitFor({ timeout: 120000 });
    assert.ok((await desk.locator('.chart .bar').count()) >= 8);
    await shot(desk, '15-console-live');
    log('console: live stream replay finished with a decision per window');

    await tid(desk, 'nav-events').click();
    await desk.waitForFunction(() => document.querySelectorAll('[data-testid="events"] tbody tr').length >= 4);
    const eventsText = await tid(desk, 'events').innerText();
    assert.ok(!/transcript/i.test(eventsText));
    await shot(desk, '16-console-events');

    await tid(desk, 'nav-policy').click();
    await tid(desk, 'policy-high').fill('65');
    await tid(desk, 'policy-save').click();
    await desk.getByText('Saved.').waitFor();
    await tid(desk, 'policy-high').fill('30');                // below "medium": must be refused
    await tid(desk, 'policy-save').click();
    await desk.getByText(/medium < high/).waitFor();
    await tid(desk, 'policy-high').fill('70');
    await tid(desk, 'policy-save').click();
    await desk.getByText('Saved.').waitFor();

    await tid(desk, 'nav-keys').click();
    await tid(desk, 'key-label').fill('e2e gateway');
    await tid(desk, 'key-create').click();
    const newKey = await tid(desk, 'key-value').innerText();
    assert.match(newKey, /^vk_service_/);
    const who = await desk.evaluate(async (k) => (await fetch('/v1/whoami', { headers: { 'X-API-Key': k } })).json(), newKey);
    assert.equal(who.role, 'service');

    await tid(desk, 'nav-model').click();
    await desk.getByText('Detection error on held-out test sets').waitFor();
    assert.ok((await desk.locator('table.data tbody tr').count()) >= 20);
    await shot(desk, '17-console-model');
    log('console: events (no transcripts), policy validation, key creation and the model evaluation page work');

    // ------------------------------------------------------------------ security headers seen by the browser
    const headers = await desk.evaluate(async () => {
      const r = await fetch('/');
      return { csp: r.headers.get('content-security-policy'), nosniff: r.headers.get('x-content-type-options'), frame: r.headers.get('x-frame-options') };
    });
    assert.match(headers.csp, /script-src 'self'/);
    assert.equal(headers.nosniff, 'nosniff');
    assert.deepEqual(problems, [], 'no console errors, page errors or CSP violations');
    console.log(`\nPASS: ${step - skipped.length} checks passed, ${skipped.length} skipped; screenshots in ${SHOTS}`);
    for (const s of skipped) console.log(`  skipped: ${s}`);
  } catch (e) {
    console.error('\nFAIL:', e.message);
    if (problems.length) console.error('browser problems:\n  ' + problems.join('\n  '));
    for (const ctx of browser.contexts()) for (const p of ctx.pages()) await p.screenshot({ path: path.join(SHOTS, `FAIL-${ctx.pages().indexOf(p)}-${browser.contexts().indexOf(ctx)}.png`), fullPage: true }).catch(() => {});
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
