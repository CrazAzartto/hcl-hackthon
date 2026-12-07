// Owner: Monika (M9) — bar chart of answer outcomes. One series, one accent (indigo), labelled axes,
// value labels on the bars, hover tooltip, and a visually hidden table for screen readers.
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Metrics } from "../../api/types";
import { share } from "./format";

const ACCENT = "#4F46E5"; // primary indigo-600
const INK = "#0F172A";
const INK_MUTED = "#475569";
const GRID = "#E2E8F0";

interface Datum {
  name: string;
  value: number;
}

export function OutcomeChart({ usage }: { usage: Metrics["usage"] }) {
  const data: Datum[] = [
    { name: "Answered", value: usage.answered },
    { name: "With conflict", value: usage.with_conflict },
    { name: "Abstained", value: usage.abstained },
  ];
  const total = usage.questions;

  return (
    <figure>
      <div className="h-64" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 24, right: 8, bottom: 24, left: 8 }} barCategoryGap="30%">
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis
              dataKey="name"
              tickLine={false}
              axisLine={{ stroke: GRID }}
              tick={{ fill: INK_MUTED, fontSize: 12 }}
              label={{ value: "Answer status", position: "insideBottom", offset: -16, fill: INK_MUTED, fontSize: 12 }}
            />
            <YAxis
              allowDecimals={false}
              tickLine={false}
              axisLine={false}
              tick={{ fill: INK_MUTED, fontSize: 12 }}
              width={48}
              label={{
                value: "Questions",
                angle: -90,
                position: "insideLeft",
                offset: 8,
                fill: INK_MUTED,
                fontSize: 12,
                style: { textAnchor: "middle" },
              }}
            />
            <Tooltip
              cursor={{ fill: "#EEF2FF" }}
              content={({ active, payload }) => {
                const d = payload?.[0]?.payload as Datum | undefined;
                if (!active || !d) return null;
                return (
                  <div className="rounded border border-border bg-surface px-3 py-2 text-xs shadow-lg">
                    <p className="font-medium text-ink">{d.name}</p>
                    <p className="tabular-nums text-ink-muted">
                      {d.value} questions · {share(d.value, total)}
                    </p>
                  </div>
                );
              }}
            />
            <Bar dataKey="value" fill={ACCENT} radius={[4, 4, 0, 0]} maxBarSize={72} isAnimationActive={false}>
              <LabelList dataKey="value" position="top" fill={INK} fontSize={12} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="sr-only">
        <caption>Questions by answer status</caption>
        <thead>
          <tr>
            <th scope="col">Status</th>
            <th scope="col">Questions</th>
            <th scope="col">Share</th>
          </tr>
        </thead>
        <tbody>
          {data.map((d) => (
            <tr key={d.name}>
              <td>{d.name}</td>
              <td>{d.value}</td>
              <td>{share(d.value, total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
