import React, {
  createContext,
  PropsWithChildren,
  useContext,
  useMemo,
  useState,
} from 'react';
import { SearchFilters, SortOrder } from '../services/api';

interface DiscoverState {
  filters: SearchFilters;
  sort: SortOrder;
  setSearch: (filters: SearchFilters, sort?: SortOrder) => void;
}

const DiscoverContext = createContext<DiscoverState | null>(null);

/** The search the Discover tab is showing, shared by its screens. */
export function DiscoverProvider({ children }: PropsWithChildren) {
  const [filters, setFilters] = useState<SearchFilters>({});
  const [sort, setSort] = useState<SortOrder>('newest');
  const value = useMemo<DiscoverState>(
    () => ({
      filters,
      sort,
      setSearch: (next, nextSort) => {
        setFilters(next);
        if (nextSort) {
          setSort(nextSort);
        }
      },
    }),
    [filters, sort],
  );
  return (
    <DiscoverContext.Provider value={value}>
      {children}
    </DiscoverContext.Provider>
  );
}

export function useDiscover(): DiscoverState {
  const state = useContext(DiscoverContext);
  if (!state) {
    throw new Error('useDiscover must be used inside DiscoverProvider');
  }
  return state;
}
