import React, { useCallback, useEffect, useState } from 'react';
import {
  FlatList,
  Pressable,
  RefreshControl,
  StyleSheet,
  View,
} from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  EmptyState,
  ErrorState,
  LoadingState,
  ScreenContainer,
} from '../../components';
import { HomeStackParamList } from '../../navigation/types';
import {
  AppNotification,
  normalizeApiError,
  NotificationPage,
  notificationService,
} from '../../services/api';
import { colors, radius, spacing } from '../../theme';
import { openDeepLink } from './deepLinks';

type Props = NativeStackScreenProps<HomeStackParamList, 'Notifications'>;

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: NotificationPage };

export function timeAgo(iso: string, now = Date.now()): string {
  const minutes = Math.max(0, Math.floor((now - Date.parse(iso)) / 60000));
  if (minutes < 1) {
    return 'just now';
  }
  if (minutes < 60) {
    return `${minutes} min ago`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return `${hours} h ago`;
  }
  const days = Math.floor(hours / 24);
  return days === 1 ? 'yesterday' : `${days} days ago`;
}

/** The member's notices, newest first. Opening one marks it read. */
export function NotificationsScreen({ navigation }: Props) {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [refreshing, setRefreshing] = useState(false);
  const [marking, setMarking] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const fetchFirst = useCallback(async () => {
    try {
      setState({ status: 'ready', page: await notificationService.list(1) });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  const reload = useCallback(async () => {
    setState({ status: 'loading' });
    await fetchFirst();
  }, [fetchFirst]);

  useEffect(() => {
    reload();
  }, [reload]);

  const refresh = async () => {
    setRefreshing(true);
    await fetchFirst();
    setRefreshing(false);
  };

  const loadMore = async () => {
    if (state.status !== 'ready' || !state.page.hasMore) {
      return;
    }
    try {
      const next = await notificationService.list(state.page.page + 1);
      const seen = new Set(state.page.items.map(item => item.id));
      setState({
        status: 'ready',
        page: {
          ...next,
          items: [
            ...state.page.items,
            ...next.items.filter(item => !seen.has(item.id)),
          ],
        },
      });
    } catch {
      // Scrolling again retries.
    }
  };

  const markLocally = (ids: Set<string> | 'all') => {
    if (state.status !== 'ready') {
      return;
    }
    const items = state.page.items.map(item =>
      ids === 'all' || ids.has(item.id) ? { ...item, read: true } : item,
    );
    setState({
      status: 'ready',
      page: {
        ...state.page,
        items,
        unread:
          ids === 'all'
            ? 0
            : Math.max(
                0,
                state.page.unread -
                  state.page.items.filter(
                    item => ids.has(item.id) && !item.read,
                  ).length,
              ),
      },
    });
  };

  const open = async (item: AppNotification) => {
    setNotice(null);
    if (!item.read) {
      try {
        await notificationService.markRead(item.id);
        markLocally(new Set([item.id]));
      } catch (error) {
        setNotice(normalizeApiError(error).message);
        return;
      }
    }
    openDeepLink(navigation, item.deep_link);
  };

  const markAll = async () => {
    setMarking(true);
    setNotice(null);
    try {
      await notificationService.markAllRead();
      markLocally('all');
    } catch (error) {
      setNotice(normalizeApiError(error).message);
    } finally {
      setMarking(false);
    }
  };

  if (state.status === 'loading') {
    return <LoadingState message="Loading notifications…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load notifications"
        message={state.message}
        onRetry={reload}
      />
    );
  }

  return (
    // The stack header already sits below the status bar.
    <ScreenContainer style={styles.container} edges={['left', 'right']}>
      <FlatList
        data={state.page.items}
        keyExtractor={item => item.id}
        renderItem={({ item }) => (
          <NotificationRow item={item} onPress={() => open(item)} />
        )}
        ListHeaderComponent={
          <View style={styles.header}>
            <AppText variant="displayMd">Notifications</AppText>
            <AppText color={colors.textSecondary}>
              {state.page.unread === 0
                ? 'You are all caught up.'
                : `${state.page.unread} unread`}
            </AppText>
            {state.page.unread > 0 && (
              <AppButton
                label="Mark all as read"
                variant="outline"
                loading={marking}
                disabled={marking}
                onPress={markAll}
              />
            )}
            {!!notice && <AppText color={colors.error}>{notice}</AppText>}
          </View>
        }
        ListEmptyComponent={
          <EmptyState
            title="No notifications yet"
            message="Interests, messages, matches and membership updates appear here."
          />
        }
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

function NotificationRow({
  item,
  onPress,
}: {
  item: AppNotification;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${item.read ? '' : 'Unread. '}${item.title}`}
      onPress={onPress}
      style={({ pressed }) => [
        styles.row,
        !item.read && styles.unread,
        pressed && styles.pressed,
      ]}
    >
      <View style={styles.rowText}>
        <AppText variant={item.read ? 'body' : 'bodyStrong'}>
          {item.title}
        </AppText>
        <AppText color={colors.textSecondary}>{item.body}</AppText>
        <AppText variant="caption" color={colors.textSecondary}>
          {timeAgo(item.created_at)}
        </AppText>
      </View>
      {!item.read && <View style={styles.dot} />}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingHorizontal: 0,
  },
  list: {
    padding: spacing.md,
    gap: spacing.sm,
  },
  header: {
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    padding: spacing.md,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  unread: {
    backgroundColor: colors.primaryLight,
  },
  pressed: {
    opacity: 0.7,
  },
  rowText: {
    flex: 1,
    gap: spacing.xs,
  },
  dot: {
    width: spacing.sm,
    height: spacing.sm,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
  },
});
