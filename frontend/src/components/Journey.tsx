import type { ReceiptEvent } from "../api";
import { elapsed } from "../format";

// What each Lambda function does, and what you would use for it on Azure.
const STEPS: Record<string, { what: string; aws: string; azure: string }> = {
  api: {
    what: "Took your request and gave the browser an upload link",
    aws: "API Gateway request",
    azure: "HTTP trigger",
  },
  read_receipt: {
    what: "Read the text on the receipt",
    aws: "New file in S3",
    azure: "Blob trigger",
  },
  save_receipt: {
    what: "Saved the result to the database",
    aws: "Message in SQS",
    azure: "Queue trigger",
  },
  clean_up: {
    what: "Marked an unfinished upload as failed",
    aws: "EventBridge schedule",
    azure: "Timer trigger",
  },
};

/** The Lambda functions that touched this receipt, in order. */
export function Journey({ events }: { events: ReceiptEvent[] }) {
  const first = events[0];
  return (
    <details className="journey">
      <summary>What happened behind the scenes</summary>
      <ol>
        {events.map((event, index) => {
          const step = STEPS[event.function];
          return (
            <li key={index}>
              <p>
                <strong>{step?.what ?? event.function}</strong>
                {first && index > 0 && <span> after {elapsed(first.at, event.at)}</span>}
              </p>
              {step && (
                <dl>
                  <dt>Function</dt>
                  <dd>{event.function}</dd>
                  <dt>Started by</dt>
                  <dd>{step.aws}</dd>
                  <dt>On Azure</dt>
                  <dd>{step.azure}</dd>
                </dl>
              )}
            </li>
          );
        })}
      </ol>
    </details>
  );
}
