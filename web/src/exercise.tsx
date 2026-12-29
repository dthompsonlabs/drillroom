import type { Count, Goal, Pace } from "./api";
import type { Tone } from "./ui";

export const time = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
export const PACES: Record<Pace, { name: string; about: (minutes: number) => string }> = {
  full: { name: "Full time", about: (minutes) => `${minutes} minutes` },
  short: { name: "Short", about: (minutes) => `${Math.round(minutes / 3)} minutes. The clock runs three times as fast.` },
  extra: { name: "Extra time", about: (minutes) => `${minutes * 2} minutes. The clock runs at half speed, and the score isn't affected.` },
  untimed: { name: "No clock", about: () => "You bring in each event when you're ready. The score isn't affected." },
};
export const STATE: Record<Goal["state"], { word: string; tone: Tone }> = {
  met: { word: "Met", tone: "good" },
  credited: { word: "Credited", tone: "good" },
  late: { word: "Late", tone: "warn" },
  missed: { word: "Missed", tone: "bad" },
  broken: { word: "Not kept", tone: "bad" },
};
export const reached = (count: Count) => count.met + count.credited;

interface Point { at: number; kind: "event" | "decision" }

/** The exercise as a line. The lists beside it hold the same moments in words, so this is hidden from screen readers. */
export function Line({ minutes, elapsed, points, timed = true }: { minutes: number; elapsed: number; points: Point[]; timed?: boolean }) {
  const place = (seconds: number) => `${Math.min(100, (seconds / (minutes * 60)) * 100)}%`;
  const step = minutes > 90 ? 30 : minutes > 40 ? 10 : 5;
  const marks = Array.from({ length: Math.floor(minutes / step) + 1 }, (_, index) => index * step);
  return (
    <div className="line" aria-hidden="true">
      <div className="lane above">{points.filter((point) => point.kind === "event").map((point, index) => <i key={index} className="pin" style={{ left: place(point.at) }} />)}</div>
      <div className="rail"><b style={{ width: place(elapsed) }} /><u style={{ left: place(elapsed) }} /></div>
      <div className="lane below">{points.filter((point) => point.kind === "decision").map((point, index) => <i key={index} className="peg" style={{ left: place(point.at) }} />)}</div>
      {timed && <div className="ticks">{marks.map((mark) => <span key={mark} style={{ left: `${(mark / minutes) * 100}%` }}>{mark}</span>)}</div>}
      <p className="key small muted"><span><i className="pin" />Event</span><span><i className="peg" />Decision</span>{timed && <span>Minutes along the line</span>}</p>
    </div>
  );
}

export const Tape = ({ children }: { children?: React.ReactNode }) => <p className="tape"><strong>Exercise</strong><span>{children ?? "Practice only. This is not a real incident."}</span></p>;
