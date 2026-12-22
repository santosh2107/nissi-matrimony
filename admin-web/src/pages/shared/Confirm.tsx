import { useEffect, useRef, useState, type ReactNode } from 'react';
import './Confirm.css';

interface ConfirmButtonProps {
  label: string;
  /** What the action does, shown in the dialog before anything happens. */
  message: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  disabled?: boolean;
  onConfirm: () => Promise<unknown> | void;
}

/** A button that asks first. The dialog stays open, showing the error, if the action fails. */
export function ConfirmButton(props: ConfirmButtonProps) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) {
      confirmRef.current?.focus();
    }
  }, [open]);

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      await props.onConfirm();
      setOpen(false);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Something went wrong');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button
        type="button"
        className={`profiles__button ${props.danger ? 'confirm__danger' : ''}`}
        disabled={props.disabled}
        onClick={() => {
          setError(null);
          setOpen(true);
        }}>
        {props.label}
      </button>
      {open && (
        <div className="confirm__backdrop">
          <div
            className="confirm__dialog"
            role="dialog"
            aria-modal="true"
            aria-label={props.label}
            onKeyDown={event => event.key === 'Escape' && !busy && setOpen(false)}>
            <h2>{props.label}?</h2>
            <div className="confirm__message">{props.message}</div>
            {error && (
              <p className="profiles__error" role="alert">
                {error}
              </p>
            )}
            <div className="profiles__filters">
              <button
                ref={confirmRef}
                type="button"
                className={`profiles__button profiles__button--primary ${props.danger ? 'confirm__danger--solid' : ''}`}
                disabled={busy}
                onClick={run}>
                {busy ? 'Working…' : (props.confirmLabel ?? 'Confirm')}
              </button>
              <button
                type="button"
                className="profiles__button"
                disabled={busy}
                onClick={() => setOpen(false)}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
