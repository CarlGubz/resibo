import type { Receipt } from "../api";
import { capitalize, money, shortDate } from "../format";

interface Props {
  receipts: Receipt[] | undefined;
  currency: string | undefined;
  onOpen: (id: string) => void;
}

function describe(receipt: Receipt): string {
  if (receipt.status === "reading") return "Reading the receipt…";
  if (receipt.status === "failed") return "Needs your help. Open it to see why.";
  const date = receipt.purchased_on ? shortDate(receipt.purchased_on) : "Date missing";
  return `${date}, ${capitalize(receipt.category)}`;
}

export function ReceiptList({ receipts, currency = "PHP", onOpen }: Props) {
  if (!receipts) return <p className="quiet">Loading your receipts…</p>;
  if (receipts.length === 0) {
    return <p className="quiet">No receipts this month. Add one above to get started.</p>;
  }
  return (
    <ul className="receipts">
      {receipts.map((receipt) => (
        <li key={receipt.id}>
          <button className={`receipt receipt-${receipt.status}`} onClick={() => onOpen(receipt.id)}>
            <span className="receipt-name">{receipt.vendor ?? receipt.filename}</span>
            <span className="receipt-note">{describe(receipt)}</span>
            {receipt.status === "ready" && (
              <span className="receipt-total">
                {receipt.total === null ? "Total missing" : money(receipt.total, currency)}
              </span>
            )}
          </button>
        </li>
      ))}
    </ul>
  );
}
