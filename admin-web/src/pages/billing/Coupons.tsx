import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  createCoupon,
  fetchCoupons,
  formatMoney,
  normalizeApiError,
  setCouponActive,
  toPaise,
  type Coupon,
} from '../../services/api';
import { formatDate } from '../profiles/labels';
import { LoadError } from '../shared/Pagination';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; coupons: Coupon[] };

function valueLabel(coupon: Coupon): string {
  return coupon.kind === 'percent' ? `${coupon.value}% off` : `${formatMoney(coupon.value, 'INR')} off`;
}

/** Discount codes. A member can use each coupon once. */
export function Coupons() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    fetchCoupons()
      .then(coupons => setState({ status: 'ready', coupons }))
      .catch(failure => setState({ status: 'error', message: normalizeApiError(failure).message }));
  }, []);

  useEffect(load, [load]);

  const toggle = async (coupon: Coupon) => {
    setError(null);
    try {
      await setCouponActive(coupon.id, !coupon.is_active);
      load();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    }
  };

  return (
    <div className="profiles">
      <h1>Coupons</h1>
      {state.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {state.status === 'error' && (
        <LoadError
          message={state.message}
          onRetry={() => {
            setState({ status: 'loading' });
            load();
          }}
        />
      )}
      {state.status === 'ready' && state.coupons.length === 0 && (
        <p className="profiles__muted">No coupons yet.</p>
      )}
      {state.status === 'ready' && state.coupons.length > 0 && (
        <table className="profiles__table">
          <thead>
            <tr>
              <th>Code</th>
              <th>Discount</th>
              <th>Used</th>
              <th>Ends</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {state.coupons.map(coupon => (
              <tr key={coupon.id}>
                <td>{coupon.code}</td>
                <td>{valueLabel(coupon)}</td>
                <td>
                  {coupon.redemptions}
                  {coupon.max_redemptions !== null && ` of ${coupon.max_redemptions}`}
                </td>
                <td>{coupon.valid_until ? formatDate(coupon.valid_until) : '—'}</td>
                <td>{coupon.is_active ? 'Active' : 'Off'}</td>
                <td>
                  <button className="profiles__button" onClick={() => toggle(coupon)}>
                    {coupon.is_active ? 'Switch off' : 'Switch on'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
      <NewCoupon onCreated={load} />
    </div>
  );
}

function NewCoupon({ onCreated }: { onCreated: () => void }) {
  const [code, setCode] = useState('');
  const [kind, setKind] = useState<'percent' | 'amount'>('percent');
  const [value, setValue] = useState('');
  const [limit, setLimit] = useState('');
  const [until, setUntil] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const amount = kind === 'percent' ? Number(value) : toPaise(value);
    if (!amount || amount <= 0) {
      setError(kind === 'percent' ? 'Enter a percentage' : 'Enter an amount in rupees');
      return;
    }
    setError(null);
    try {
      await createCoupon({
        code,
        kind,
        value: amount,
        plan_id: null,
        max_redemptions: limit ? Number(limit) : null,
        valid_until: until ? new Date(until).toISOString() : null,
      });
      setCode('');
      setValue('');
      setLimit('');
      setUntil('');
      onCreated();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    }
  };

  return (
    <form className="profiles__card" onSubmit={submit}>
      <h2>New coupon</h2>
      <div className="profiles__filters">
        <label className="profiles__field">
          Code
          <input value={code} placeholder="WELCOME10" onChange={event => setCode(event.target.value)} />
        </label>
        <label className="profiles__field">
          Kind
          <select value={kind} onChange={event => setKind(event.target.value as 'percent' | 'amount')}>
            <option value="percent">Percent off</option>
            <option value="amount">Rupees off</option>
          </select>
        </label>
        <label className="profiles__field">
          {kind === 'percent' ? 'Percent' : 'Rupees'}
          <input value={value} inputMode="decimal" onChange={event => setValue(event.target.value)} />
        </label>
        <label className="profiles__field">
          Uses allowed (empty: no limit)
          <input type="number" min={1} value={limit} onChange={event => setLimit(event.target.value)} />
        </label>
        <label className="profiles__field">
          Ends
          <input type="date" value={until} onChange={event => setUntil(event.target.value)} />
        </label>
      </div>
      <button className="profiles__button profiles__button--primary" type="submit">
        Create coupon
      </button>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
