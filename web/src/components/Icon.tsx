/** Small inline icons (drawn for this project; no third-party artwork). */
const PATHS: Record<string, string> = {
  shield: 'M12 2.5 4.5 5.5v6c0 4.6 3.1 8.3 7.5 10 4.4-1.7 7.5-5.4 7.5-10v-6L12 2.5Z',
  check: 'm5 12.5 4.5 4.5L19 7.5',
  alert: 'M12 3.5 2.5 20h19L12 3.5Zm0 6v5m0 2.5v.5',
  stop: 'M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19ZM7 12h10',
  mic: 'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Zm-6 9a6 6 0 0 0 12 0m-6 6v3',
  file: 'M6 3h8l4 4v14H6V3Zm8 0v4h4',
  people: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm-6.5 9a6.5 6.5 0 0 1 13 0M17 11a3 3 0 1 0-1-5.8M18 20h3.5a5.5 5.5 0 0 0-5-5.5',
  settings: 'M4 7h9m4 0h3M4 17h3m4 0h9M13 4.5v5M7 14.5v5',
  phone: 'M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Zm3 15h2',
  plus: 'M12 5v14M5 12h14',
  back: 'M15 5l-7 7 7 7',
  trash: 'M5 7h14M10 7V4h4v3m-7 0 1 13h8l1-13',
  key: 'M14.5 9.5a4 4 0 1 0-3.2 3.9L9 15.7V18H6.7v2.3H3.5v-3l6.2-6.2a4 4 0 0 0 4.8-1.6Z',
  wave: 'M3 12h2m3-5v10m4-13v16m4-12v8m3-5v2',
  question: 'M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19Zm-2.5 7a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1 1-1.1 1.8m0 2.5v.5',
};

export function Icon({ name, size = 20, label }: { name: keyof typeof PATHS | string; size?: number; label?: string }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" role={label ? 'img' : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
      <path d={PATHS[name] ?? PATHS.shield} />
    </svg>
  );
}
