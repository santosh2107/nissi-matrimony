import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FlatList, RefreshControl, StatusBar, StyleSheet, View } from 'react-native';
import { BottomTabNavigationProp } from '@react-navigation/bottom-tabs';
import { useFocusEffect } from '@react-navigation/native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import {
  AppButton,
  AppText,
  BellIcon,
  ChoiceChips,
  DashboardIcon,
  EmptyState,
  ErrorState,
  IconButton,
  LoadingState,
  ProfileCardItem,
  ScreenContainer,
} from '../../components';
import { BottomTabParamList, HomeStackParamList } from '../../navigation/types';
import {
  MatchCard,
  MatchPage,
  matchService,
  normalizeApiError,
  notificationService,
} from '../../services/api';
import { colors, radius, spacing } from '../../theme';
import { cardDetails } from '../discover/format';
import { openDeepLink } from '../home/deepLinks';
import { HomeNotices } from '../home/HomeNotices';

type Props = NativeStackScreenProps<HomeStackParamList, 'Matches'>;
type Mode = 'recommended' | 'daily' | 'new';

const MODES = [
  { value: 'recommended', label: 'Best matches' },
  { value: 'daily', label: 'Today' },
  { value: 'new', label: 'New' },
] as const;

type Results =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: MatchPage };

function fetchMatches(mode: Mode, page: number): Promise<MatchPage> {
  if (mode === 'daily') {
    return matchService.daily();
  }
  return matchService.recommended(page, mode === 'new');
}

export function MatchesScreen({ navigation }: Props) {
  const insets = useSafeAreaInsets();
  // White status-bar icons over the plum band while this screen is open.
  useFocusEffect(
    useCallback(() => {
      StatusBar.setBarStyle('light-content');
      return () => StatusBar.setBarStyle('dark-content');
    }, []),
  );
  const [mode, setMode] = useState<Mode>('recommended');
  const [results, setResults] = useState<Results>({ status: 'loading' });
  const [loadingMore, setLoadingMore] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [unread, setUnread] = useState(0);

  // The bell's count is fetched each time Home is shown, so it falls after
  // the member reads their notifications and comes back.
  useFocusEffect(
    useCallback(() => {
      let active = true;
      notificationService
        .dashboard()
        .then(dashboard => {
          if (active) {
            setUnread(Number(dashboard?.unread_notifications ?? 0) || 0);
          }
        })
        .catch(() => {
          // Without a count the bell still opens Notifications.
        });
      return () => {
        active = false;
      };
    }, []),
  );

  const reload = useCallback(async () => {
    setResults({ status: 'loading' });
    try {
      setResults({ status: 'ready', page: await fetchMatches(mode, 1) });
    } catch (error) {
      setResults({
        status: 'error',
        message: normalizeApiError(error).message,
      });
    }
  }, [mode]);

  useEffect(() => {
    reload();
  }, [reload]);

  // Feedback given on a profile can change the list, so check again quietly
  // when the member comes back to it.
  const shown = useRef(false);
  useEffect(
    () =>
      navigation.addListener('focus', () => {
        if (!shown.current) {
          shown.current = true;
          return;
        }
        fetchMatches(mode, 1)
          .then(page => setResults({ status: 'ready', page }))
          .catch(() => undefined);
      }),
    [navigation, mode],
  );

  const refresh = async () => {
    setRefreshing(true);
    try {
      setResults({ status: 'ready', page: await fetchMatches(mode, 1) });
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
      const next = await fetchMatches(mode, results.page.page + 1);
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

  const openProfile = (card: MatchCard) =>
    navigation.navigate('ProfileDetail', { id: card.id, name: card.full_name });

  const header = (
    <View style={styles.header}>
      {/* A plum band across the top, under the status bar, holds the greeting. */}
      <View style={[styles.hero, { paddingTop: insets.top + spacing.md }]}>
        <View style={styles.topBar}>
          <AppText variant="bodyStrong" color={colors.textInverse} style={styles.welcome}>
            Welcome to Nissi Matrimony
          </AppText>
          <IconButton
            label="Dashboard"
            icon={<DashboardIcon color={colors.textInverse} />}
            onPress={() => navigation.navigate('Dashboard')}
          />
          <IconButton
            label="Notifications"
            icon={<BellIcon color={colors.textInverse} />}
            badge={unread}
            onPress={() => navigation.navigate('Notifications')}
          />
        </View>
        <AppText variant="displayMd" color={colors.textInverse}>
          Your matches
        </AppText>
        <AppText variant="caption" color={colors.primaryLight}>
          Suggested from your partner preferences
        </AppText>
      </View>
      <HomeNotices onOpen={link => openDeepLink(navigation, link)} />
      <ChoiceChips
        label="Show"
        hideLabel
        scroll
        options={MODES}
        value={mode}
        onChange={setMode}
      />
      <View style={styles.countRow}>
        <AppText variant="bodyStrong" style={styles.count}>
          {results.status === 'ready' && results.page.total > 0
            ? `${results.page.total} ${results.page.total === 1 ? 'match' : 'matches'}`
            : ''}
        </AppText>
        <AppButton
          label="Must-haves"
          variant="outline"
          style={styles.mustHaves}
          onPress={() => navigation.navigate('MatchSettings')}
        />
      </View>
    </View>
  );

  return (
    <ScreenContainer style={styles.container} edges={['left', 'right']}>
      <FlatList
        data={results.status === 'ready' ? results.page.items : []}
        keyExtractor={card => card.id}
        renderItem={({ item }) => (
          <ProfileCardItem
            card={item}
            details={cardDetails(item)}
            score={item.score}
            highlight={item.highlights[0]}
            onPress={() => openProfile(item)}
          />
        )}
        ListHeaderComponent={header}
        ListEmptyComponent={
          <ListState
            results={results}
            mode={mode}
            onRetry={reload}
            onAddPreferences={() =>
              navigation
                .getParent<BottomTabNavigationProp<BottomTabParamList>>()
                ?.navigate('Profile', { screen: 'Preferences' })
            }
          />
        }
        ListFooterComponent={
          loadingMore ? (
            <LoadingState message="Loading more…" />
          ) : results.status === 'ready' && results.page.total > 0 ? (
            <AppText
              variant="caption"
              color={colors.textSecondary}
              style={styles.footnote}
            >
              A match score shows how well your preferences line up; it does
              not predict a successful marriage.
            </AppText>
          ) : undefined
        }
        ItemSeparatorComponent={Separator}
        contentContainerStyle={styles.list}
        onEndReached={mode === 'daily' ? undefined : loadMore}
        onEndReachedThreshold={0.5}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={refresh}
            colors={[colors.primary]}
          />
        }
      />
      {/* Plum behind the status bar, so scrolled cards never sit under the clock. */}
      <View style={[styles.statusStrip, { height: insets.top }]} />
    </ScreenContainer>
  );
}

function Separator() {
  return <View style={styles.separator} />;
}

function ListState({
  results,
  mode,
  onRetry,
  onAddPreferences,
}: {
  results: Results;
  mode: Mode;
  onRetry: () => void;
  onAddPreferences: () => void;
}) {
  if (results.status === 'loading') {
    return <LoadingState message="Finding your matches…" />;
  }
  if (results.status === 'error') {
    return (
      <ErrorState
        title="Could not load your matches"
        message={results.message}
        onRetry={onRetry}
      />
    );
  }
  if (mode === 'new') {
    return (
      <EmptyState
        title="No new matches"
        message="No newly approved profiles fit your preferences yet. Check back soon."
      />
    );
  }
  return (
    <EmptyState
      title="No matches yet"
      message="New members are approved every day. Adding or widening your partner preferences can also help."
      actionLabel="Edit partner preferences"
      onAction={onAddPreferences}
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
  hero: {
    // Bleeds past the list's padding to reach the screen edges.
    marginHorizontal: -spacing.md,
    marginTop: -spacing.md,
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.lg,
    gap: spacing.xs,
    backgroundColor: colors.primary,
    borderBottomLeftRadius: radius.lg,
    borderBottomRightRadius: radius.lg,
  },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
  },
  welcome: {
    flex: 1,
  },
  footnote: {
    textAlign: 'center',
    marginTop: spacing.lg,
    marginBottom: spacing.md,
    paddingHorizontal: spacing.md,
  },
  countRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
  },
  count: {
    flex: 1,
  },
  mustHaves: {
    minHeight: 40,
    paddingHorizontal: spacing.md,
  },
  separator: {
    height: spacing.md,
  },
  statusStrip: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    backgroundColor: colors.primary,
  },
});
