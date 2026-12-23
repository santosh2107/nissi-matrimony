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
  AppText,
  Avatar,
  EmptyState,
  ErrorState,
  LoadingState,
  ScreenContainer,
} from '../../components';
import { ChatStackParamList } from '../../navigation/types';
import {
  chatService,
  Conversation,
  mediaUrl,
  normalizeApiError,
} from '../../services/api';
import { useChat } from '../../store/ChatContext';
import { colors, radius, spacing } from '../../theme';
import { messagePreview, shortWhen } from './format';

type Props = NativeStackScreenProps<ChatStackParamList, 'Conversations'>;

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; items: Conversation[] };

export function conversationName(conversation: Conversation): string {
  return (
    conversation.profile?.full_name ??
    conversation.profile?.profile_id ??
    'Member'
  );
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(part => part[0]!.toUpperCase())
    .join('');
}

/** The member's conversations with their connections, latest first. */
export function ConversationsScreen({ navigation }: Props) {
  const { socket, refreshUnread } = useChat();
  const [state, setState] = useState<State>({ status: 'loading' });
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const list = await chatService.conversations();
      setState({ status: 'ready', items: list.items });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // Returning from a conversation, or any new message, changes the list.
  useEffect(() => navigation.addListener('focus', load), [navigation, load]);
  useEffect(
    () =>
      socket?.subscribe(event => {
        if (event.type === 'message') {
          load();
        }
      }),
    [socket, load],
  );

  const refresh = async () => {
    setRefreshing(true);
    await load();
    refreshUnread();
    setRefreshing(false);
  };

  if (state.status === 'loading') {
    return <LoadingState message="Loading your conversations…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load your conversations"
        message={state.message}
        onRetry={() => {
          setState({ status: 'loading' });
          load();
        }}
      />
    );
  }

  return (
    <ScreenContainer style={styles.screen}>
      <AppText variant="displayMd" style={styles.title}>
        Chat
      </AppText>
      <FlatList
        data={state.items}
        keyExtractor={item => item.id}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={refresh} />
        }
        contentContainerStyle={
          state.items.length ? undefined : styles.emptyList
        }
        ListEmptyComponent={
          <EmptyState
            title="No conversations yet"
            message="Once you are connected with a member, open their profile and tap Send message."
          />
        }
        ItemSeparatorComponent={Separator}
        renderItem={({ item }) => (
          <ConversationRow
            conversation={item}
            onPress={() =>
              navigation.navigate('Conversation', {
                conversationId: item.id,
                name: conversationName(item),
              })
            }
          />
        )}
      />
    </ScreenContainer>
  );
}

function Separator() {
  return <View style={styles.separator} />;
}

function ConversationRow({
  conversation,
  onPress,
}: {
  conversation: Conversation;
  onPress: () => void;
}) {
  const name = conversationName(conversation);
  const last = conversation.last_message;
  const mine = !!last && last.sender_id !== conversation.other_user_id;
  const unread = conversation.unread_count;
  const photo = conversation.profile?.photo_url;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`Conversation with ${name}`}
      onPress={onPress}
      style={({ pressed }) => [styles.row, pressed && styles.pressed]}
    >
      <Avatar
        uri={photo ? mediaUrl(photo) : undefined}
        initials={initials(name)}
        gender={conversation.profile?.gender ?? null}
      />
      <View style={styles.rowText}>
        <View style={styles.rowTop}>
          <AppText variant="bodyStrong" numberOfLines={1} style={styles.grow}>
            {name}
          </AppText>
          {!!last && (
            <AppText variant="caption" color={colors.textSecondary}>
              {shortWhen(last.created_at)}
            </AppText>
          )}
        </View>
        <View style={styles.rowTop}>
          <AppText
            variant="caption"
            numberOfLines={1}
            color={unread ? colors.textPrimary : colors.textSecondary}
            style={styles.grow}
          >
            {last ? `${mine ? 'You: ' : ''}${messagePreview(last)}` : ''}
          </AppText>
          {unread > 0 && (
            <View style={styles.badge}>
              <AppText variant="caption" color={colors.textInverse}>
                {unread > 99 ? '99+' : unread}
              </AppText>
            </View>
          )}
        </View>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  screen: {
    paddingHorizontal: 0,
  },
  title: {
    paddingHorizontal: spacing.md,
    marginBottom: spacing.sm,
  },
  emptyList: {
    flexGrow: 1,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
  },
  pressed: {
    backgroundColor: colors.primaryLight,
  },
  rowText: {
    flex: 1,
    gap: spacing.xs,
  },
  rowTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  grow: {
    flex: 1,
  },
  badge: {
    minWidth: spacing.lg,
    paddingHorizontal: spacing.xs,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
    alignItems: 'center',
  },
  separator: {
    height: StyleSheet.hairlineWidth,
    backgroundColor: colors.divider,
    marginLeft: spacing.md,
  },
});
