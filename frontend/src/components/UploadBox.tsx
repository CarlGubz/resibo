import { useState } from "react";
import { ACCEPTED_TYPES, type Api, checkFile } from "../api";

interface Props {
  api: Api;
  onUploaded: () => void;
}

export function UploadBox({ api, onUploaded }: Props) {
  const [sending, setSending] = useState(0);
  const [isOver, setIsOver] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);

  async function add(files: File[]) {
    const found = files.map(checkFile);
    setProblems(found.filter((problem) => problem !== null));
    const good = files.filter((_, index) => found[index] === null);

    setSending((count) => count + good.length);
    for (const file of good) {
      try {
        await api.upload(file);
        onUploaded();
      } catch (error) {
        setProblems((current) => [...current, (error as Error).message]);
      } finally {
        setSending((count) => count - 1);
      }
    }
  }

  return (
    <div>
      <label
        className={isOver ? "upload upload-over" : "upload"}
        onDragOver={(event) => {
          event.preventDefault();
          setIsOver(true);
        }}
        onDragLeave={() => setIsOver(false)}
        onDrop={(event) => {
          event.preventDefault();
          setIsOver(false);
          void add([...event.dataTransfer.files]);
        }}
      >
        <input
          type="file"
          multiple
          accept={ACCEPTED_TYPES.join(",")}
          onChange={(event) => {
            const files = [...(event.target.files ?? [])];
            event.target.value = ""; // so the same file can be chosen again
            void add(files);
          }}
        />
        <span className="upload-title">{sending > 0 ? `Sending ${sending}…` : "Add receipts"}</span>
        <span>Take a photo, or drop files here. JPG, PNG or one-page PDF, up to 10 MB each.</span>
      </label>
      {problems.length > 0 && (
        <ul className="notice notice-problem" role="alert">
          {problems.map((problem, index) => (
            <li key={index}>{problem}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
