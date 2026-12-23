import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  createMasterItem,
  fetchMasterData,
  normalizeApiError,
  updateMasterItem,
  type MasterCategory,
  type MasterItem,
} from '../../services/api';
import { ConfirmButton } from '../shared/Confirm';
import { LoadError } from '../shared/Pagination';
import { StatusPill } from '../shared/StatusPill';
import '../profiles/Profiles.css';

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; items: MasterItem[] };

const CATEGORIES: { value: MasterCategory; label: string }[] = [
  { value: 'religion', label: 'Religions' },
  { value: 'mother_tongue', label: 'Mother tongues' },
  { value: 'education', label: 'Education' },
  { value: 'profession', label: 'Professions' },
  { value: 'state', label: 'States' },
  { value: 'city', label: 'Cities' },
];

/** The lists members choose from. Items are switched off, never deleted. */
export function MasterData() {
  const [category, setCategory] = useState<MasterCategory>('religion');
  const [states, setStates] = useState<MasterItem[]>([]);
  const [stateId, setStateId] = useState('');
  const [list, setList] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    if (category === 'city' && states.length === 0) {
      fetchMasterData('state')
        .then(items => {
          setStates(items);
          setStateId(current => current || items[0]?.id || '');
        })
        .catch(error => setList({ status: 'error', message: normalizeApiError(error).message }));
    }
  }, [category, states.length]);

  const load = useCallback(() => {
    if (category === 'city' && !stateId) {
      return;
    }
    fetchMasterData(category, category === 'city' ? stateId : undefined)
      .then(items => setList({ status: 'ready', items }))
      .catch(error => setList({ status: 'error', message: normalizeApiError(error).message }));
  }, [category, stateId]);

  useEffect(load, [load]);

  const toggle = async (item: MasterItem) => {
    try {
      await updateMasterItem(item.id, { is_active: !item.is_active });
    } catch (failure) {
      throw new Error(normalizeApiError(failure).message);
    }
    load();
  };

  return (
    <div className="profiles">
      <h1>Master data</h1>
      <NewItem
        category={category}
        parentId={category === 'city' ? stateId : null}
        onCreated={load}
      />
      <div className="profiles__filters" role="tablist">
        {CATEGORIES.map(item => (
          <button
            key={item.value}
            role="tab"
            aria-selected={item.value === category}
            className={`profiles__filter ${item.value === category ? 'profiles__filter--active' : ''}`}
            onClick={() => {
              setList({ status: 'loading' });
              setCategory(item.value);
            }}>
            {item.label}
          </button>
        ))}
      </div>
      {category === 'city' && (
        <label className="profiles__field">
          State
          <select
            value={stateId}
            onChange={event => {
              setList({ status: 'loading' });
              setStateId(event.target.value);
            }}>
            {states.map(item => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
      )}
      {list.status === 'loading' && <p className="profiles__muted">Loading…</p>}
      {list.status === 'error' && <LoadError message={list.message} onRetry={load} />}
      {list.status === 'ready' && list.items.length === 0 && (
        <p className="profiles__muted">Nothing in this list yet.</p>
      )}
      {list.status === 'ready' && list.items.length > 0 && (
        <table className="profiles__table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Order</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.items.map(item => (
              <tr key={item.id}>
                <td>{item.label}</td>
                <td>{item.sort_order}</td>
                <td>
                  <StatusPill
                    value={item.is_active ? 'shown' : 'switched_off'}
                    label={item.is_active ? 'Shown' : 'Switched off'}
                  />
                </td>
                <td>
                  <ConfirmButton
                    danger={item.is_active}
                    label={item.is_active ? 'Switch off' : 'Switch on'}
                    message={
                      item.is_active
                        ? `“${item.label}” is no longer offered to members. Profiles that use it keep it.`
                        : `“${item.label}” is offered to members again.`
                    }
                    onConfirm={() => toggle(item)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function NewItem(props: { category: MasterCategory; parentId: string | null; onCreated: () => void }) {
  const [label, setLabel] = useState('');
  const [order, setOrder] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      await createMasterItem({
        category: props.category,
        label: label.trim(),
        parent_id: props.parentId,
        sort_order: Number(order) || 0,
      });
      setLabel('');
      setOrder('');
      props.onCreated();
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    }
  };

  return (
    <form className="profiles__card" onSubmit={submit}>
      <h2>Add to {CATEGORIES.find(item => item.value === props.category)?.label ?? 'this list'}</h2>
      <div className="profiles__filters">
        <label className="profiles__field">
          Name
          <input required maxLength={80} value={label} onChange={event => setLabel(event.target.value)} />
        </label>
        <label className="profiles__field">
          Order
          <input type="number" min={0} max={10000} value={order} placeholder="0" onChange={event => setOrder(event.target.value)} />
        </label>
        <button className="profiles__button profiles__button--primary" type="submit">
          Add
        </button>
      </div>
      {error && (
        <p className="profiles__error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
