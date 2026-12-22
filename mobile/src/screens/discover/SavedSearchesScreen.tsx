import React, { useCallback, useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, View } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../components';
import { DiscoverStackParamList } from '../../navigation/types';
import {
  discoveryService,
  normalizeApiError,
  RecentSearch,
  SavedSearch,
  SearchFilters,
} from '../../services/api';
import { useDiscover } from '../../store/DiscoverContext';
import { colors, spacing } from '../../theme';
import { describeFilters } from './format';

type Props = NativeStackScreenProps<DiscoverStackParamList, 'SavedSearches'>;

type Lists =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; saved: SavedSearch[]; recent: RecentSearch[] };

export function SavedSearchesScreen({ navigation }: Props) {
  const { setSearch } = useDiscover();
  const [lists, setLists] = useState<Lists>({ status: 'loading' });
  const [actionError, setActionError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setLists({ status: 'loading' });
    try {
      const [saved, recent] = await Promise.all([
        discoveryService.savedSearches(),
        discoveryService.recentSearches(),
      ]);
      setLists({ status: 'ready', saved, recent });
    } catch (error) {
      setLists({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  const run = (filters: SearchFilters) => {
    setSearch(filters);
    navigation.goBack();
  };

  const act = async (action: () => Promise<void>) => {
    setActionError(null);
    try {
      await action();
      await reload();
    } catch (error) {
      setActionError(normalizeApiError(error).message);
    }
  };

  const confirmDelete = (saved: SavedSearch) =>
    Alert.alert('Delete saved search?', `"${saved.name}" will be removed.`, [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: () => act(() => discoveryService.deleteSavedSearch(saved.id)),
      },
    ]);

  if (lists.status === 'loading') {
    return <LoadingState />;
  }
  if (lists.status === 'error') {
    return (
      <ErrorState
        title="Could not load your searches"
        message={lists.message}
        onRetry={reload}
      />
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.content}>
      <AppText variant="displayMd">Saved searches</AppText>
      {!!actionError && <AppText color={colors.error}>{actionError}</AppText>}
      {lists.saved.length === 0 ? (
        <EmptyState
          title="No saved searches"
          message="Set filters, then save them from the Filters screen."
        />
      ) : (
        lists.saved.map(saved => (
          <Card key={saved.id} style={styles.item}>
            <AppText variant="subheading">{saved.name}</AppText>
            <AppText variant="caption" color={colors.textSecondary}>
              {describeFilters(saved.filters)}
            </AppText>
            <View style={styles.row}>
              <AppButton
                label="Search"
                onPress={() => run(saved.filters)}
                style={styles.grow}
              />
              <AppButton
                label="Delete"
                variant="outline"
                onPress={() => confirmDelete(saved)}
                style={styles.grow}
              />
            </View>
          </Card>
        ))
      )}
      <AppText variant="heading">Recent searches</AppText>
      {lists.recent.length === 0 ? (
        <AppText color={colors.textSecondary}>No recent searches.</AppText>
      ) : (
        <>
          {lists.recent.map(recent => (
            <Card key={recent.created_at} style={styles.item}>
              <AppText>{describeFilters(recent.filters)}</AppText>
              <AppButton
                label="Search again"
                variant="outline"
                onPress={() => run(recent.filters)}
              />
            </Card>
          ))}
          <AppButton
            label="Clear recent searches"
            variant="outline"
            onPress={() => act(discoveryService.clearRecentSearches)}
          />
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    gap: spacing.md,
    padding: spacing.lg,
  },
  item: {
    gap: spacing.sm,
  },
  row: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  grow: {
    flex: 1,
  },
});
