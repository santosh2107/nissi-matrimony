import { useEffect, useState, type FormEvent } from 'react';
import {
  cancelSubscription,
  fetchPayments,
  formatMoney,
  normalizeApiError,
  refundPayment,
  toPaise,
  type AdminPayment,
  type Page,
  type PaymentSummary,
} from '../../services/api';
import { formatDate } from '../profiles/labels';
import { LoadError, Pagination } from '../shared/Pagination';
import { durationLabel } from './labels';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: Page<AdminPayment>; summary: PaymentSummary };

/** Payments in a period, with refunds. Payment records cannot be changed. */
export function Payments() {
  const [range, setRange] = useState({ start: '', end: '' });
  const [draft, setDraft] = useState(range);
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    let isCurrent = true;
    fetchPayments(range, page)
      .then(result => isCurrent && setState({ status: 'ready', ...result }))
      .catch(
        error =>
          isCurrent && setState({ status: 'error', message: normalizeApiError(error).message }),
      );
    return () => {
      isCurrent = false;
    };
  }, [range, page, attempt]);

  const reload = () => {
    setState({ status: 'loading' });
    setAttempt(a => a + 1);
  };

  const search = (event: FormEvent) => {
    event.preventDefault();
    setState({ status: 'loading' });
    setRange(draft);
    setPage(1);
  };

  return (
    <div className="profiles">
      <h1>Payments</h1>
      <form className="profiles__filters" onSubmit={search}>
        <label className="profiles__field">
          From
          <input
            type="date"
            value={draft.start}
            onChange={event => setDraft({ ...draft, start: event.target.value })}
          />
        </label>
        <label className="profiles__field">
          Before
          <input
            type="date"
            value={draft.end}
            onChange={event => setDraft({ ...draft, end: event.target.value })}
          />
        </label>
        <button className="profiles__button" type="submit">
          Show
        </button>
      </form>

      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && <LoadError message={state.message} onRetry={reload} />}
      {state.status === 'ready' && (
        <>
          <Summary summary={state.summary} />
          {state.page.items.length === 0 ? (
            <p className="profiles__muted">No payments in this period.</p>
          ) : (
            <>
              {state.page.items.map(payment => (
                <PaymentCard key={payment.id} payment={payment} onChange={reload} />
              ))}
              <Pagination
                page={state.page.page}
                pageSize={state.page.pageSize}
                total={state.page.total}
                noun="payments"
                onChange={next => {
                  setState({ status: 'loading' });
                  setPage(next);
                }}
              />
            </>
          )}
        </>
      )}
    </div>
  );
}

function Summary({ summary }: { summary: PaymentSummary }) {
  const money = (paise: number) => formatMoney(paise, summary.currency);
  return (
    <p>
      <strong>{summary.payments}</strong> payments · collected{' '}
      <strong>{money(summary.collected_paise)}</strong> · refunded{' '}
      <strong>{money(summary.refunded_paise)}</strong> · net <strong>{money(summary.net_paise)}</strong>
    </p>
  );
}

function PaymentCard({ payment, onChange }: { payment: AdminPayment; onChange: () => void }) {
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const [endMembership, setEndMembership] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const money = (paise: number) => formatMoney(paise, payment.currency);
  const left = payment.amount_paise - payment.refunded_paise;

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      onChange();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    } finally {
      setBusy(false);
    }
  };

  const refund = (event: FormEvent) => {
    event.preventDefault();
    const paise = amount.trim() ? toPaise(amount) : undefined;
    if (paise === null) {
      setError('Enter the amount in rupees, or leave it empty to refund the rest');
      return;
    }
    if (reason.trim().length < 3) {
      setError('Give a reason for the refund');
      return;
    }
    run(() =>
      refundPayment(payment.id, {
        ...(paise ? { amount_paise: paise } : {}),
        reason: reason.trim(),
        end_subscription: endMembership,
      }),
    );
  };

  const endNow = () => {
    if (reason.trim().length < 3) {
      setError('Give a reason for ending the membership');
      return;
    }
    run(() => cancelSubscription(payment.subscription_id!, reason.trim()));
  };

  return (
    <section className="profiles__card">
      <h2>
        {payment.plan_name} · {durationLabel(payment.duration_months)} · {money(payment.amount_paise)}
      </h2>
      <p className="profiles__muted">
        {formatDate(payment.captured_at)} · {payment.profile_code ?? 'Account erased'} ·{' '}
        {payment.provider} {payment.provider_payment_id} · invoice {payment.invoice_number ?? '—'}
        {payment.coupon_code && ` · coupon ${payment.coupon_code} (−${money(payment.discount_paise)})`}
      </p>
      <p>
        Membership: {payment.subscription_status ?? '—'}
        {payment.refunded_paise > 0 && ` · refunded ${money(payment.refunded_paise)}`}
      </p>
      {payment.refunds.map(item => (
        <p key={item.id} className="profiles__muted">
          Refund {money(item.amount_paise)} ({item.status}) on {formatDate(item.created_at)}: {item.reason}
        </p>
      ))}
      {left > 0 && (
        <form className="profiles__filters" onSubmit={refund}>
          <label className="profiles__field">
            Refund amount (empty: the rest, {money(left)})
            <input value={amount} inputMode="decimal" onChange={event => setAmount(event.target.value)} />
          </label>
          <label className="profiles__field profiles__field--wide">
            Reason
            <input value={reason} onChange={event => setReason(event.target.value)} />
          </label>
          <label className="profiles__field">
            <span>
              <input
                type="checkbox"
                checked={endMembership}
                onChange={event => setEndMembership(event.target.checked)}
              />{' '}
              End the membership now
            </span>
          </label>
          <button className="profiles__button" type="submit" disabled={busy}>
            Refund
          </button>
          {payment.subscription_id &&
            ['active', 'upcoming'].includes(payment.subscription_status ?? '') && (
              <button className="profiles__button" type="button" disabled={busy} onClick={endNow}>
                End membership without refund
              </button>
            )}
        </form>
      )}
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
