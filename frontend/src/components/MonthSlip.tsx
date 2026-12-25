import type { Summary } from "../api";
import { capitalize, money, monthName, shiftMonth } from "../format";

interface Props {
  month: string;
  summary: Summary | undefined;
  onMonthChange: (month: string) => void;
}

/** The month's spending, laid out as one long receipt. */
export function MonthSlip({ month, summary, onMonthChange }: Props) {
  const previous = shiftMonth(month, -1);
  const next = shiftMonth(month, 1);
  const current = summary?.month === month ? summary : undefined;

  return (
    <section className="slip" aria-label={`Spending in ${monthName(month)}`}>
      <div className="slip-month">
        <button aria-label={`Go to ${monthName(previous)}`} onClick={() => onMonthChange(previous)}>
          ‹
        </button>
        <h2>{monthName(month)}</h2>
        <button aria-label={`Go to ${monthName(next)}`} onClick={() => onMonthChange(next)}>
          ›
        </button>
      </div>

      {current && (
        <div key={month} className="slip-body">
          {current.by_category.length === 0 ? (
            <p className="slip-empty">Nothing recorded this month.</p>
          ) : (
            <dl>
              {current.by_category.map((row) => (
                <div key={row.category} className="slip-row">
                  <dt>{capitalize(row.category)}</dt>
                  <dd>{money(row.total, current.currency)}</dd>
                </div>
              ))}
            </dl>
          )}
          <p className="slip-total">
            <span>Total</span>
            <strong>{money(current.total, current.currency)}</strong>
          </p>
          <p className="slip-count">
            {current.receipt_count === 1 ? "1 receipt" : `${current.receipt_count} receipts`}
          </p>
        </div>
      )}
    </section>
  );
}
