import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { App } from './App';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// The service worker makes the app installable and lets other apps share a voice note to it.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    // Without it the app still works; only installing and "share to the app" are unavailable
    // (browsers refuse a service worker when the HTTPS certificate is not trusted).
    navigator.serviceWorker.register('/sw.js').catch(() => undefined);
  });
}
