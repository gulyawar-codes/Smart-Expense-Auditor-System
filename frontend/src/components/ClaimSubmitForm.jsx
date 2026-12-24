import { useState } from "react";

const ACCEPTED_FILE_TYPES = ".jpg,.jpeg,.png,.webp,.pdf";

export default function ClaimSubmitForm({ isSubmitting, onSubmitText, onSubmitFile }) {
  const [mode, setMode] = useState("text");
  const [rawText, setRawText] = useState("");
  const [file, setFile] = useState(null);
  const [localError, setLocalError] = useState("");

  function switchMode(nextMode) {
    setMode(nextMode);
    setLocalError("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setLocalError("");

    if (mode === "text") {
      const cleaned = rawText.trim();
      if (!cleaned) {
        setLocalError("Paste receipt text before submitting.");
        return;
      }
      const submitted = await onSubmitText(cleaned);
      if (submitted) {
        setRawText("");
      }
      return;
    }

    if (!file) {
      setLocalError("Choose a receipt file before submitting.");
      return;
    }
    const submitted = await onSubmitFile(file);
    if (submitted) {
      setFile(null);
      form.reset();
    }
  }

  return (
    <section className="panel">
      <h2>Submit a claim</h2>
      <div className="mode-toggle" role="tablist" aria-label="Submit mode">
        <button
          type="button"
          className={mode === "text" ? "btn btn-toggle active" : "btn btn-toggle"}
          onClick={() => switchMode("text")}
          disabled={isSubmitting}
        >
          Paste text
        </button>
        <button
          type="button"
          className={mode === "file" ? "btn btn-toggle active" : "btn btn-toggle"}
          onClick={() => switchMode("file")}
          disabled={isSubmitting}
        >
          Upload file
        </button>
      </div>

      {localError && (
        <div className="error-banner" role="alert">
          {localError}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        {mode === "text" ? (
          <div className="field">
            <label htmlFor="raw-text">Receipt text</label>
            <textarea
              id="raw-text"
              name="raw_text"
              rows={5}
              placeholder="UBER TRIP #1200 - 2026-12-04 - Total INR 1,200.00"
              value={rawText}
              onChange={(event) => setRawText(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : (
          <div className="field">
            <label htmlFor="receipt-file">Receipt file</label>
            <input
              id="receipt-file"
              name="receipt_file"
              type="file"
              accept={ACCEPTED_FILE_TYPES}
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              disabled={isSubmitting}
            />
          </div>
        )}

        <button className="btn" type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Submitting..." : "Submit claim"}
        </button>
      </form>
    </section>
  );
}
