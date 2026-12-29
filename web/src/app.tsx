export const LINKS = [
  { to: "/", label: "Scenarios", end: true },
  { to: "/past", label: "Past exercises", end: false },
];

export const Mark = () => (
  <svg viewBox="0 0 32 32" aria-hidden="true">
    <rect className="brand-mark" width="32" height="32" rx="7" />
    <path className="brand-line" d="M16 6.500a9.500 9.500 0 1 1-9.500 9.500" />
    <path className="brand-hand" d="M16 11v5l4 2.500" />
  </svg>
);

export const Sample = () => (
  <>
    <span className="status good">Met</span> <span className="status warn">Late</span> <span className="status bad">Missed</span>
  </>
);
