import { useMutation, useQuery } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { type Api, CATEGORIES, type Category, type Receipt, type ReceiptDetail } from "../api";
import { capitalize } from "../format";
import { Journey } from "./Journey";

interface Props {
  api: Api;
  id: string;
  onClose: () => void;
  /** Called after a save (with the new version) or a delete (with nothing). */
  onChanged: (saved?: Receipt) => void;
}

export function ReceiptDialog({ api, id, onClose, onChanged }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);

  const { data: receipt, error } = useQuery({
    queryKey: ["receipt", id],
    queryFn: () => api.getReceipt(id),
    gcTime: 0, // links to the photo expire, so always ask for a new one
    refetchOnWindowFocus: false,
    refetchInterval: (query) => (query.state.data?.status === "reading" ? 2000 : false),
  });

  return (
    <dialog
      ref={dialog}
      className="dialog"
      aria-label="Receipt"
      onClose={onClose}
      onClick={(event) => event.target === dialog.current && dialog.current.close()}
    >
      <div className="dialog-body">
        <button className="dialog-close" aria-label="Close" onClick={() => dialog.current?.close()}>
          ×
        </button>
        {error && !receipt && <p role="alert">{error.message}</p>}
        {!error && !receipt && <p className="quiet">Loading…</p>}
        {receipt && (
          <>
            <Photo receipt={receipt} />
            <div>
              {/* A new key resets the form when the text reader finishes while this is open. */}
              <EditForm key={receipt.status} api={api} receipt={receipt} onChanged={onChanged} />
              <Journey events={receipt.events} />
            </div>
          </>
        )}
      </div>
    </dialog>
  );
}

function Photo({ receipt }: { receipt: ReceiptDetail }) {
  const [missing, setMissing] = useState(false);
  if (missing) return <p className="photo quiet">There is no picture for this receipt.</p>;
  if (receipt.filename.toLowerCase().endsWith(".pdf")) {
    return (
      <p className="photo">
        <a href={receipt.file_url} target="_blank" rel="noreferrer">
          Open {receipt.filename}
        </a>
      </p>
    );
  }
  return (
    <a className="photo" href={receipt.file_url} target="_blank" rel="noreferrer">
      <img src={receipt.file_url} alt="The receipt you added" onError={() => setMissing(true)} />
    </a>
  );
}

function EditForm({ api, receipt, onChanged }: Pick<Props, "api" | "onChanged"> & { receipt: ReceiptDetail }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const save = useMutation({
    mutationFn: (form: FormData) =>
      api.updateReceipt(receipt.id, {
        vendor: String(form.get("vendor")),
        total: String(form.get("total")),
        purchased_on: String(form.get("purchased_on")),
        category: form.get("category") as Category,
      }),
    onSuccess: onChanged,
  });
  const remove = useMutation({
    mutationFn: () => api.deleteReceipt(receipt.id),
    onSuccess: () => onChanged(),
  });
  const problem = save.error ?? remove.error;

  return (
    <form
      className="form"
      onSubmit={(event: SubmitEvent<HTMLFormElement>) => {
        event.preventDefault();
        save.mutate(new FormData(event.currentTarget));
      }}
    >
      {receipt.status === "reading" && (
        <p className="notice">Still reading. You can wait, or type the details in now.</p>
      )}
      {receipt.failure_reason && (
        <p className="notice notice-problem">{receipt.failure_reason}</p>
      )}

      <label>
        Shop
        <input name="vendor" required maxLength={200} defaultValue={receipt.vendor ?? ""} />
      </label>
      <div className="form-pair">
        <label>
          Total
          <input
            name="total"
            type="number"
            inputMode="decimal"
            min="0"
            max="9999999999.99"
            step="0.01"
            required
            defaultValue={receipt.total ?? ""}
          />
        </label>
        <label>
          Date on the receipt
          <input
            name="purchased_on"
            type="date"
            min="2000-01-01"
            max="2099-12-31"
            required
            defaultValue={receipt.purchased_on ?? ""}
          />
        </label>
      </div>
      <label>
        Category
        <select name="category" defaultValue={receipt.category}>
          {CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {capitalize(category)}
            </option>
          ))}
        </select>
      </label>

      {problem && (
        <p className="notice notice-problem" role="alert">
          {problem.message}
        </p>
      )}
      <div className="form-actions">
        <button className="button" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save receipt"}
        </button>
        {isConfirming ? (
          <button
            type="button"
            className="button button-danger"
            disabled={remove.isPending}
            onClick={() => remove.mutate()}
          >
            Yes, delete it for good
          </button>
        ) : (
          <button type="button" className="link-button" onClick={() => setIsConfirming(true)}>
            Delete receipt
          </button>
        )}
      </div>
    </form>
  );
}
