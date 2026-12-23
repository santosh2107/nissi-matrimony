import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, View } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  ChoiceChips,
  EmptyState,
  ErrorState,
  LoadingState,
  ProfileCardItem,
  ScreenContainer,
} from '../../components';
import { InterestsStackParamList } from '../../navigation/types';
import {
  connectionService,
  InterestAction,
  InterestItem,
  InterestStatus,
  ListPage,
  normalizeApiError,
  ProfileCard,
} from '../../services/api';
import { colors, spacing } from '../../theme';
import { cardDetails } from '../discover/format';

type Props = NativeStackScreenProps<InterestsStackParamList, 'InterestsHome'>;
type ListView = 'received' | 'sent' | 'connections' | 'shortlist';

const VIEWS = [
  { value: 'received', label: 'Received' },
  { value: 'sent', label: 'Sent' },
  { value: 'connections', label: 'Connected' },
  { value: 'shortlist', label: 'Shortlist' },
] as const;

const STATUSES = [
  { value: 'pending', label: 'Waiting' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'rejected', label: 'Declined' },
  { value: 'withdrawn', label: 'Withdrawn' },
] as const;

/** One row of any of the lists: a profile, and what to say or do about it. */
type Row = {
  key: string;
  profile: ProfileCard;
  note?: string | null;
  interest?: InterestItem;
};

type Results =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: ListPage<Row> };

async function fetchRows(
  view: ListView,
  status: InterestStatus,
  page: number,
): Promise<ListPage<Row>> {
  if (view === 'connections') {
    const result = await connectionService.connections(page);
    return {
      ...result,
      items: result.items.map(item => ({
        key: item.id,
        profile: item.profile,
      })),
    };
  }
  if (view === 'shortlist') {
    const result = await connectionService.shortlist(page);
    return {
      ...result,
      items: result.items.map(item => ({
        key: item.profile.id,
        profile: item.profile,
        note: item.note,
      })),
    };
  }
  const result = await connectionService.interests(view, status, page);
  return {
    ...result,
    items: result.items.map(item => ({
      key: item.id,
      profile: item.profile,
      interest: item,
    })),
  };
}

/** Interests received and sent, connections and the member's shortlist. */
export function InterestsScreen({ navigation }: Props) {
  const [view, setView] = useState<ListView>('received');
  const [status, setStatus] = useState<InterestStatus>('pending');
  const [results, setResults] = useState<Results>({ status: 'loading' });
  const [refreshing, setRefreshing] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [working, setWorking] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setResults({ status: 'loading' });
    try {
      setResults({ status: 'ready', page: await fetchRows(view, status, 1) });
    } catch (error) {
      setResults({
        status: 'error',
        message: normalizeApiError(error).message,
      });
    }
  }, [view, status]);

  useEffect(() => {
    setNotice(null);
    reload();
  }, [reload]);

  // Answering on a profile changes these lists, so check again on return.
  const shown = useRef(false);
  useEffect(
    () =>
      navigation.addListener('focus', () => {
        if (!shown.current) {
          shown.current = true;
          return;
        }
        fetchRows(view, status, 1)
          .then(page => setResults({ status: 'ready', page }))
          .catch(() => undefined);
      }),
    [navigation, view, status],
  );

  const refresh = async () => {
    setRefreshing(true);
    try {
      setResults({ status: 'ready', page: await fetchRows(view, status, 1) });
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
      const next = await fetchRows(view, status, results.page.page + 1);
      const seen = new Set(results.page.items.map(row => row.key));
      setResults({
        status: 'ready',
        page: {
          ...next,
          items: [
            ...results.page.items,
            ...next.items.filter(row => !seen.has(row.key)),
          ],
        },
      });
    } catch {
      // The list stays as it is; scrolling again retries.
    } finally {
      setLoadingMore(false);
    }
  };

  const act = async (
    row: Row,
    action: () => Promise<unknown>,
    done: string,
  ) => {
    setWorking(row.key);
    setNotice(null);
    try {
      await action();
      setNotice(done);
      await refresh();
    } catch (error) {
      setNotice(normalizeApiError(error).message);
    } finally {
      setWorking(null);
    }
  };

  const answer = (row: Row, action: InterestAction, done: string) => {
    const interest = row.interest;
    if (interest) {
      act(
        row,
        () => connectionService.answerInterest(interest.id, action),
        done,
      );
    }
  };

  const renderActions = (row: Row) => {
    const busy = working === row.key;
    if (view === 'shortlist') {
      return (
        <AppButton
          label="Remove from shortlist"
          variant="outline"
          disabled={busy}
          onPress={() =>
            act(
              row,
              () => connectionService.removeFromShortlist(row.profile.id),
              'Removed from your shortlist.',
            )
          }
        />
      );
    }
    if (row.interest?.status !== 'pending') {
      return null;
    }
    if (view === 'received') {
      return (
        <View style={styles.actions}>
          <AppButton
            label="Accept"
            style={styles.grow}
            disabled={busy}
            onPress={() =>
              answer(row, 'accept', 'Interest accepted. You are now connected.')
            }
          />
          <AppButton
            label="Decline"
            variant="outline"
            style={styles.grow}
            disabled={busy}
            onPress={() => answer(row, 'reject', 'Interest declined.')}
          />
        </View>
      );
    }
    return (
      <AppButton
        label="Withdraw"
        variant="outline"
        disabled={busy}
        onPress={() => answer(row, 'withdraw', 'Interest withdrawn.')}
      />
    );
  };

  const header = (
    <View style={styles.header}>
      <AppText variant="displayMd">Interests</AppText>
      <ChoiceChips
        label="Show"
        scroll
        options={VIEWS}
        value={view}
        onChange={setView}
      />
      {(view === 'received' || view === 'sent') && (
        <ChoiceChips
          label="Status"
          scroll
          options={STATUSES}
          value={status}
          onChange={setStatus}
        />
      )}
      {view === 'shortlist' && (
        <AppText variant="caption" color={colors.textSecondary}>
          Only you can see your shortlist.
        </AppText>
      )}
      {!!notice && <AppText color={colors.primary}>{notice}</AppText>}
    </View>
  );

  return (
    <ScreenContainer style={styles.container}>
      <FlatList
        data={results.status === 'ready' ? results.page.items : []}
        keyExtractor={row => row.key}
        renderItem={({ item }) => (
          <View style={styles.row}>
            <ProfileCardItem
              card={item.profile}
              details={cardDetails(item.profile)}
              highlight={item.note ?? undefined}
              onPress={() =>
                navigation.navigate('ProfileDetail', {
                  id: item.profile.id,
                  name: item.profile.full_name,
                })
              }
            />
            {renderActions(item)}
          </View>
        )}
        ListHeaderComponent={header}
        ListEmptyComponent={
          <ListState
            results={results}
            view={view}
            status={status}
            onRetry={reload}
          />
        }
        ListFooterComponent={
          loadingMore ? <LoadingState message="Loading more…" /> : undefined
        }
        ItemSeparatorComponent={Separator}
        contentContainerStyle={styles.list}
        onEndReached={loadMore}
        onEndReachedThreshold={0.5}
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

const EMPTY: Record<ListView, { title: string; message: string }> = {
  received: {
    title: 'No interests here',
    message: 'Interests other members send you will appear here.',
  },
  sent: {
    title: 'No interests here',
    message: 'Open a profile you like and send an interest.',
  },
  connections: {
    title: 'No connections yet',
    message:
      'When a member accepts your interest, or you accept theirs, you are connected.',
  },
  shortlist: {
    title: 'Your shortlist is empty',
    message: 'Shortlist profiles to come back to them later.',
  },
};

function ListState({
  results,
  view,
  status,
  onRetry,
}: {
  results: Results;
  view: ListView;
  status: InterestStatus;
  onRetry: () => void;
}) {
  if (results.status === 'loading') {
    return <LoadingState message="Loading…" />;
  }
  if (results.status === 'error') {
    return (
      <ErrorState
        title="Could not load this list"
        message={results.message}
        onRetry={onRetry}
      />
    );
  }
  const empty = EMPTY[view];
  const waiting =
    status === 'pending' || view === 'connections' || view === 'shortlist';
  return (
    <EmptyState
      title={empty.title}
      message={waiting ? empty.message : 'Nothing with this status.'}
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
  row: {
    gap: spacing.sm,
  },
  actions: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  grow: {
    flex: 1,
  },
  separator: {
    height: spacing.md,
  },
});
