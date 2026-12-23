import React, { useCallback, useEffect, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, View } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  AppTextInput,
  ChoiceChips,
  EmptyState,
  ErrorState,
  LoadingState,
  ProfileCardItem,
  ScreenContainer,
} from '../../components';
import { DiscoverStackParamList } from '../../navigation/types';
import {
  activeFilters,
  discoveryService,
  normalizeApiError,
  ProfileCard,
  ResultPage,
} from '../../services/api';
import { useDiscover } from '../../store/DiscoverContext';
import { colors, spacing } from '../../theme';
import { cardDetails, describeFilters } from './format';

type Props = NativeStackScreenProps<DiscoverStackParamList, 'DiscoverHome'>;
type Mode = 'search' | 'new' | 'nearby';

const MODES = [
  { value: 'search', label: 'All' },
  { value: 'new', label: 'New' },
  { value: 'nearby', label: 'Near me' },
] as const;

type Results =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: ResultPage };

export function DiscoverHomeScreen({ navigation }: Props) {
  const { filters, sort, setSearch } = useDiscover();
  const [mode, setMode] = useState<Mode>('search');
  const [profileId, setProfileId] = useState(filters.profile_id ?? '');
  const [results, setResults] = useState<Results>({ status: 'loading' });
  const [loadingMore, setLoadingMore] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  // Clearing filters or running a saved search replaces the ID being searched.
  useEffect(() => {
    setProfileId(filters.profile_id ?? '');
  }, [filters.profile_id]);

  const fetchPage = useCallback(
    (page: number) => {
      if (mode === 'new') {
        return discoveryService.newProfiles(page);
      }
      if (mode === 'nearby') {
        return discoveryService.nearby(page);
      }
      return discoveryService.search(filters, sort, page);
    },
    [mode, filters, sort],
  );

  const reload = useCallback(async () => {
    setResults({ status: 'loading' });
    try {
      setResults({ status: 'ready', page: await fetchPage(1) });
    } catch (error) {
      setResults({
        status: 'error',
        message: normalizeApiError(error).message,
      });
    }
  }, [fetchPage]);

  useEffect(() => {
    reload();
  }, [reload]);

  const refresh = async () => {
    setRefreshing(true);
    try {
      setResults({ status: 'ready', page: await fetchPage(1) });
    } catch (error) {
      setResults({
        status: 'error',
        message: normalizeApiError(error).message,
      });
    } finally {
      setRefreshing(false);
    }
  };

  const loadMore = async () => {
    if (results.status !== 'ready' || !results.page.hasMore || loadingMore) {
      return;
    }
    setLoadingMore(true);
    try {
      const next = await fetchPage(results.page.page + 1);
      const seen = new Set(results.page.items.map(card => card.id));
      setResults({
        status: 'ready',
        page: {
          ...next,
          items: [
            ...results.page.items,
            ...next.items.filter(card => !seen.has(card.id)),
          ],
        },
      });
    } catch {
      // The list stays as it is; scrolling again retries.
    } finally {
      setLoadingMore(false);
    }
  };

  const searchById = () => {
    const code = profileId.trim().toUpperCase();
    setMode('search');
    setSearch(code ? { profile_id: code } : {});
  };

  const filterCount = Object.keys(activeFilters(filters)).length;

  const header = (
    <View style={styles.header}>
      <AppText variant="displayMd">Discover</AppText>
      <View style={styles.idRow}>
        <View style={styles.idInput}>
          <AppTextInput
            label="Search by profile ID"
            hideLabel
            placeholder="Profile ID, e.g. NM100001"
            autoCapitalize="characters"
            autoCorrect={false}
            value={profileId}
            onChangeText={setProfileId}
            onSubmitEditing={searchById}
            returnKeyType="search"
          />
        </View>
        <AppButton label="Go" onPress={searchById} style={styles.goButton} />
      </View>
      <ChoiceChips
        label="Show"
        options={MODES}
        value={mode}
        onChange={setMode}
      />
      <View style={styles.countRow}>
        <View style={styles.countText}>
          <AppText variant="bodyStrong">
            {results.status === 'ready' && results.page.total > 0
              ? `${results.page.total} ${results.page.total === 1 ? 'profile' : 'profiles'}`
              : ''}
          </AppText>
          {mode === 'search' && (
            <AppText variant="caption" color={colors.textSecondary} numberOfLines={1}>
              {describeFilters(filters)}
            </AppText>
          )}
        </View>
        {mode === 'search' && (
          <>
            <AppButton
              label={filterCount ? `Filters (${filterCount})` : 'Filters'}
              variant="outline"
              onPress={() => navigation.navigate('Filters')}
              style={styles.action}
            />
            <AppButton
              label="Saved"
              variant="outline"
              onPress={() => navigation.navigate('SavedSearches')}
              style={styles.action}
            />
          </>
        )}
      </View>
    </View>
  );

  const openProfile = (card: ProfileCard) =>
    navigation.navigate('ProfileDetail', { id: card.id, name: card.full_name });

  return (
    <ScreenContainer style={styles.container}>
      <FlatList
        data={results.status === 'ready' ? results.page.items : []}
        keyExtractor={card => card.id}
        renderItem={({ item }) => (
          <ProfileCardItem
            card={item}
            details={cardDetails(item)}
            onPress={() => openProfile(item)}
          />
        )}
        ListHeaderComponent={header}
        ListEmptyComponent={
          <ListState
            results={results}
            mode={mode}
            onRetry={reload}
            onClearFilters={() => {
              setProfileId('');
              setSearch({});
            }}
            hasFilters={filterCount > 0}
          />
        }
        ListFooterComponent={
          loadingMore ? <LoadingState message="Loading more…" /> : undefined
        }
        ItemSeparatorComponent={Separator}
        contentContainerStyle={styles.list}
        onEndReached={loadMore}
        onEndReachedThreshold={0.5}
        keyboardShouldPersistTaps="handled"
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={refresh}
            colors={[colors.primary]}
          />
        }
      />
    </ScreenContainer>
  );
}

function Separator() {
  return <View style={styles.separator} />;
}

function ListState({
  results,
  mode,
  hasFilters,
  onRetry,
  onClearFilters,
}: {
  results: Results;
  mode: Mode;
  hasFilters: boolean;
  onRetry: () => void;
  onClearFilters: () => void;
}) {
  if (results.status === 'loading') {
    return <LoadingState message="Finding profiles…" />;
  }
  if (results.status === 'error') {
    return (
      <ErrorState
        title="Could not load profiles"
        message={results.message}
        onRetry={onRetry}
      />
    );
  }
  if (mode === 'nearby' && !results.page.near) {
    return (
      <EmptyState
        title="Add where you live"
        message="Fill in your country and state in your profile to see members near you."
      />
    );
  }
  if (mode === 'search' && hasFilters) {
    return (
      <EmptyState
        title="No profiles match"
        message="Try fewer filters or a wider range."
        actionLabel="Clear filters"
        onAction={onClearFilters}
      />
    );
  }
  return (
    <EmptyState
      title="No profiles yet"
      message={
        mode === 'new'
          ? 'No new profiles in the last few weeks. Check back soon.'
          : 'New members are approved every day. Check back soon.'
      }
    />
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 0,
  },
  list: {
    padding: spacing.md,
    flexGrow: 1,
  },
  header: {
    gap: spacing.md,
    marginBottom: spacing.md,
  },
  idRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  idInput: {
    flex: 1,
  },
  goButton: {
    minWidth: 64,
  },
  countRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  countText: {
    flex: 1,
  },
  action: {
    minHeight: 40,
    paddingHorizontal: spacing.md,
  },
  separator: {
    height: spacing.sm,
  },
});
