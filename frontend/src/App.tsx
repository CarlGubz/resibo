import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { Api, Receipt } from "./api";
import { MonthSlip } from "./components/MonthSlip";
import { ReceiptDialog } from "./components/ReceiptDialog";
import { ReceiptList } from "./components/ReceiptList";
import { UploadBox } from "./components/UploadBox";
import { monthName, monthOf } from "./format";

interface Props {
  api: Api;
  isLocal: boolean;
  onSignOut: () => void;
}

const STOP_CHECKING_AFTER_MS = 5 * 60 * 1000;

const isBeingRead = (receipt: Receipt) =>
  receipt.status === "reading" &&
  Date.now() - Date.parse(receipt.created_at) < STOP_CHECKING_AFTER_MS;

export function App({ api, isLocal, onSignOut }: Props) {
  const [month, setMonth] = useState(() => monthOf(new Date()));
  const [openId, setOpenId] = useState<string | null>(null);
  const [filedIn, setFiledIn] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const { data, error, refetch } = useQuery({
    queryKey: ["month", month],
    queryFn: () => api.getMonth(month),
    placeholderData: keepPreviousData,
    // While a receipt is being read, look again every two seconds.
    refetchInterval: (query) => (query.state.data?.receipts.some(isBeingRead) ? 2000 : false),
  });

  const goTo = (newMonth: string) => {
    setMonth(newMonth);
    setFiledIn(null);
  };

  /** A receipt dated in another month leaves this list, so say where it went. */
  const sayWhereItWent = (receipt: Receipt) => {
    const itsMonth = receipt.purchased_on?.slice(0, 7);
    if (itsMonth && itsMonth !== month) setFiledIn(itsMonth);
  };

  const wasReading = useRef<string[]>([]);
  useEffect(() => {
    if (!data) return;
    const listed = new Set(data.receipts.map((receipt) => receipt.id));
    for (const id of wasReading.current) {
      if (!listed.has(id)) {
        api.getReceipt(id).then(sayWhereItWent, () => {}); // not found means it was deleted
      }
    }
    wasReading.current = data.receipts.filter(isBeingRead).map((receipt) => receipt.id);
  }, [data]);

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["month"] });

  return (
    <>
      <header className="top-bar">
        <h1 className="wordmark">Resibo</h1>
        {isLocal ? (
          <p>Practice mode: details are made up, because the text reader only runs on AWS.</p>
        ) : (
          <button className="link-button" onClick={onSignOut}>
            Sign out
          </button>
        )}
      </header>

      <main className="layout">
        <MonthSlip month={month} summary={data?.summary} onMonthChange={goTo} />

        <div className="desk">
          <UploadBox api={api} onUploaded={refresh} />

          <div role="status">
            {filedIn && (
              <p className="notice">
                Saved under {monthName(filedIn)}, the date on the receipt.
                <button className="link-button" onClick={() => goTo(filedIn)}>
                  Go to {monthName(filedIn)}
                </button>
              </p>
            )}
          </div>

          {error && !data ? (
            <p className="notice notice-problem" role="alert">
              Your receipts didn't load. {error.message}
              <button className="link-button" onClick={() => refetch()}>
                Try again
              </button>
            </p>
          ) : (
            <ReceiptList
              receipts={data?.receipts}
              currency={data?.summary.currency}
              onOpen={setOpenId}
            />
          )}
        </div>
      </main>

      {openId && (
        <ReceiptDialog
          key={openId}
          api={api}
          id={openId}
          onClose={() => setOpenId(null)}
          onChanged={(saved) => {
            setOpenId(null);
            if (saved) sayWhereItWent(saved);
            refresh();
          }}
        />
      )}
    </>
  );
}
