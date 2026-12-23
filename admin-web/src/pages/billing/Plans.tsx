import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  addPrice,
  createPlan,
  fetchPlans,
  formatMoney,
  normalizeApiError,
  setPriceActive,
  toPaise,
  updatePlan,
  type AdminPlan,
  type AdminPlans,
  type PlanFeatures,
} from '../../services/api';
import { LoadError } from '../shared/Pagination';
import { durationLabel } from './labels';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; data: AdminPlans };

const NO_FEATURES: PlanFeatures = {
  advanced_search: false,
  visibility_boost: false,
  chat: false,
  contact_access: false,
  interests_per_day: null,
};

const SWITCHES: [keyof Omit<PlanFeatures, 'interests_per_day'>, string][] = [
  ['advanced_search', 'Advanced search filters'],
  ['visibility_boost', 'Shown first in search'],
  ['chat', 'Chat with connections'],
  ['contact_access', 'See shared contact details'],
];

function interestsLabel(limit: number | null): string {
  if (limit === null) return 'Free limit';
  return limit === 0 ? 'Unlimited' : `${limit} a day`;
}

/** Paid membership plans. Members keep what they bought when a plan changes. */
export function Plans() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  const load = useCallback(() => {
    fetchPlans()
      .then(data => setState({ status: 'ready', data }))
      .catch(error => setState({ status: 'error', message: normalizeApiError(error).message }));
  }, []);

  useEffect(load, [load]);

  if (state.status === 'loading') return <p className="profiles__muted">Loading…</p>;
  if (state.status === 'error') {
    return (
      <LoadError
        message={state.message}
        onRetry={() => {
          setState({ status: 'loading' });
          load();
        }}
      />
    );
  }

  const { data } = state;
  return (
    <div className="profiles">
      <h1>Plans</h1>
      <p className="profiles__muted">
        Free members: {interestsLabel(data.free.interests_per_day)} interests
        {SWITCHES.filter(([key]) => data.free[key]).map(([, label]) => `, ${label.toLowerCase()}`)}.
        The free tier is set in the server configuration.
      </p>
      {data.plans.length === 0 && <p className="profiles__muted">No paid plans yet.</p>}
      {data.plans.map(plan => (
        <PlanCard key={plan.id} plan={plan} durations={data.durations} currency={data.currency} onChange={load} />
      ))}
      <NewPlan onCreated={load} />
    </div>
  );
}

function FeatureFields({
  value,
  onChange,
}: {
  value: PlanFeatures;
  onChange: (next: PlanFeatures) => void;
}) {
  return (
    <>
      <div className="profiles__checks">
        {SWITCHES.map(([key, label]) => (
          <label key={key} className="profiles__check">
            <input
              type="checkbox"
              checked={value[key]}
              onChange={event => onChange({ ...value, [key]: event.target.checked })}
            />
            {label}
          </label>
        ))}
      </div>
      <div className="profiles__filters">
      <label className="profiles__field profiles__field--wide">
        Interests a day (empty: free limit, 0: unlimited)
        <input
          type="number"
          min={0}
          value={value.interests_per_day ?? ''}
          onChange={event =>
            onChange({
              ...value,
              interests_per_day: event.target.value === '' ? null : Number(event.target.value),
            })
          }
        />
      </label>
      </div>
    </>
  );
}

function PlanCard({
  plan,
  durations,
  currency,
  onChange,
}: {
  plan: AdminPlan;
  durations: number[];
  currency: string;
  onChange: () => void;
}) {
  const [features, setFeatures] = useState(plan.features);
  const [months, setMonths] = useState(durations[0]);
  const [amount, setAmount] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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

  const submitPrice = (event: FormEvent) => {
    event.preventDefault();
    const paise = toPaise(amount);
    if (paise === null) {
      setError('Enter a price in rupees');
      return;
    }
    run(() => addPrice(plan.id, months, paise)).then(() => setAmount(''));
  };

  return (
    <section className="profiles__card">
      <h2>
        {plan.name} <span className="profiles__muted">({plan.code})</span>{' '}
        {plan.is_active ? '· On sale' : '· Switched off'}
      </h2>
      {plan.description && <p>{plan.description}</p>}
      <button
        className="profiles__button"
        disabled={busy}
        onClick={() => run(() => updatePlan(plan.id, { is_active: !plan.is_active }))}>
        {plan.is_active ? 'Switch off' : 'Put on sale'}
      </button>

      <h3>Prices</h3>
      {plan.prices.length === 0 && <p className="profiles__muted">No prices yet.</p>}
      <table className="profiles__table">
        <tbody>
          {plan.prices.map(price => (
            <tr key={price.id}>
              <td>{durationLabel(price.duration_months)}</td>
              <td>{formatMoney(price.amount_paise, price.currency)}</td>
              <td>{price.is_active ? 'Current' : 'Old'}</td>
              <td>
                <button
                  className="profiles__button"
                  disabled={busy}
                  onClick={() => run(() => setPriceActive(price.id, !price.is_active))}>
                  {price.is_active ? 'Switch off' : 'Use again'}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <form className="profiles__filters" onSubmit={submitPrice}>
        <label className="profiles__field">
          Duration
          <select value={months} onChange={event => setMonths(Number(event.target.value))}>
            {durations.map(option => (
              <option key={option} value={option}>
                {durationLabel(option)}
              </option>
            ))}
          </select>
        </label>
        <label className="profiles__field">
          Price ({currency}, tax included)
          <input value={amount} inputMode="decimal" onChange={event => setAmount(event.target.value)} />
        </label>
        <button className="profiles__button" type="submit" disabled={busy}>
          Set price
        </button>
      </form>

      <h3>Features</h3>
      <FeatureFields value={features} onChange={setFeatures} />
      <button
        className="profiles__button"
        disabled={busy}
        onClick={() => run(() => updatePlan(plan.id, { features }))}>
        Save features
      </button>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

function NewPlan({ onCreated }: { onCreated: () => void }) {
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [features, setFeatures] = useState(NO_FEATURES);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      await createPlan({ code, name, description: description.trim() || null, features });
      setCode('');
      setName('');
      setDescription('');
      setFeatures(NO_FEATURES);
      onCreated();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    }
  };

  return (
    <form className="profiles__card" onSubmit={submit}>
      <h2>New plan</h2>
      <p className="profiles__muted">New plans start switched off, so you can add prices first.</p>
      <div className="profiles__filters">
        <label className="profiles__field">
          Code
          <input value={code} placeholder="gold" onChange={event => setCode(event.target.value)} />
        </label>
        <label className="profiles__field">
          Name
          <input value={name} onChange={event => setName(event.target.value)} />
        </label>
        <label className="profiles__field">
          Description
          <input value={description} onChange={event => setDescription(event.target.value)} />
        </label>
      </div>
      <FeatureFields value={features} onChange={setFeatures} />
      <button className="profiles__button profiles__button--primary" type="submit">
        Create plan
      </button>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
