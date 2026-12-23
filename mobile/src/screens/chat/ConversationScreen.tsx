import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Alert,
  FlatList,
  Image,
  Linking,
  Pressable,
  StyleSheet,
  View,
} from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { launchImageLibrary } from 'react-native-image-picker';
import {
  AppButton,
  AppText,
  AppTextInput,
  CameraIcon,
  Checkbox,
  EmptyState,
  ErrorState,
  IconButton,
  KeyboardAwareView,
  LoadingState,
  SendIcon,
} from '../../components';
import { ChatStackParamList } from '../../navigation/types';
import {
  ChatAttachment,
  ChatMessage,
  chatService,
  connectionService,
  Conversation,
  mediaUrl,
  MESSAGES_PER_PAGE,
  MessageStatus,
  newClientMessageId,
  normalizeApiError,
  ReportReason,
} from '../../services/api';
import { useChat } from '../../store/ChatContext';
import { colors, radius, spacing } from '../../theme';
import { ReportReasonField } from '../connections/ProfileActions';
import { clockTime, presenceText } from './format';

type Props = NativeStackScreenProps<ChatStackParamList, 'Conversation'>;

/** Errors that mean the member can no longer use this conversation. */
const CLOSED = new Set([
  'NOT_FOUND',
  'NOT_CONNECTED',
  'MEMBER_UNAVAILABLE',
  'ACCOUNT_INACTIVE',
  'NOT_A_MEMBER',
]);
const TYPING_SHOWN_MS = 4000;
const TYPING_SENT_EVERY_MS = 3000;
const PHOTO_PICKER = { mediaType: 'photo', selectionLimit: 1 } as const;
const STATUS_RANK: Record<MessageStatus, number> = {
  sent: 0,
  delivered: 1,
  read: 2,
};
const TICKS: Record<MessageStatus, string> = {
  sent: '✓',
  delivered: '✓✓',
  read: '✓✓ Read',
};

/** A message on its way: shown at once, replaced by the saved one. */
interface Pending {
  clientId: string;
  body: string | null;
  attachment: ChatAttachment | null;
  state: 'sending' | 'failed';
  error?: string;
  createdAt: string;
}

type Load =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'closed'; message: string }
  | { status: 'ready' };

function merge(current: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const byId = new Map(current.map(message => [message.id, message]));
  incoming.forEach(message => byId.set(message.id, message));
  return [...byId.values()].sort((a, b) => a.seq - b.seq);
}

export function ConversationScreen({ navigation, route }: Props) {
  const { conversationId, name } = route.params;
  const { socket, status, refreshUnread } = useChat();
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pending, setPending] = useState<Pending[]>([]);
  const [hasOlder, setHasOlder] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [typing, setTyping] = useState(false);
  const [draft, setDraft] = useState('');
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [safety, setSafety] = useState(false);

  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const pendingRef = useRef(pending);
  pendingRef.current = pending;
  const otherId = conversation?.other_user_id;
  const lastRead = useRef(0);
  const lastTypingSent = useRef(0);
  const typingTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fail = useCallback((error: unknown) => {
    const { code, message } = normalizeApiError(error);
    setLoad(
      CLOSED.has(code)
        ? { status: 'closed', message }
        : { status: 'error', message },
    );
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const [details, page] = await Promise.all([
        chatService.conversation(conversationId),
        chatService.messages(conversationId),
      ]);
      setConversation(details);
      setMessages(page);
      setHasOlder(page.length >= MESSAGES_PER_PAGE);
      setLoad({ status: 'ready' });
    } catch (error) {
      fail(error);
    }
  }, [conversationId, fail]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const confirm = useCallback((message: ChatMessage) => {
    setPending(list =>
      list.filter(item => item.clientId !== message.client_message_id),
    );
    setMessages(list => merge(list, [message]));
  }, []);

  const markFailed = useCallback((clientId: string, error: string) => {
    setPending(list =>
      list.map(item =>
        item.clientId === clientId ? { ...item, state: 'failed', error } : item,
      ),
    );
  }, []);

  /** Sends on the socket when it is up, otherwise through the API. */
  const deliver = useCallback(
    (item: Pending) => {
      const sent = socket?.send({
        type: 'send',
        conversation_id: conversationId,
        client_message_id: item.clientId,
        body: item.body,
        attachment_id: item.attachment?.id ?? null,
      });
      if (sent) {
        return;
      }
      chatService
        .send(
          conversationId,
          item.clientId,
          item.body,
          item.attachment?.id ?? null,
        )
        .then(confirm)
        .catch(error =>
          markFailed(item.clientId, normalizeApiError(error).message),
        );
    },
    [socket, conversationId, confirm, markFailed],
  );

  const queue = (body: string | null, attachment: ChatAttachment | null) => {
    const item: Pending = {
      clientId: newClientMessageId(),
      body,
      attachment,
      state: 'sending',
      createdAt: new Date().toISOString(),
    };
    setPending(list => [...list, item]);
    deliver(item);
  };

  const retry = (item: Pending) => {
    const again: Pending = { ...item, state: 'sending', error: undefined };
    setPending(list =>
      list.map(entry => (entry.clientId === item.clientId ? again : entry)),
    );
    deliver(again);
  };

  // Live events for this conversation.
  useEffect(
    () =>
      socket?.subscribe(event => {
        if (event.type === 'message' || event.type === 'ack') {
          if (event.message.conversation_id !== conversationId) {
            return;
          }
          confirm(event.message);
          if (event.message.sender_id === otherId) {
            setTyping(false);
          }
        } else if (event.type === 'receipt') {
          if (
            event.conversation_id !== conversationId ||
            event.user_id !== otherId
          ) {
            return;
          }
          setMessages(list =>
            list.map(message =>
              message.status &&
              message.seq <= event.up_to_seq &&
              STATUS_RANK[event.status] > STATUS_RANK[message.status]
                ? { ...message, status: event.status }
                : message,
            ),
          );
        } else if (event.type === 'typing') {
          if (
            event.conversation_id !== conversationId ||
            event.user_id !== otherId
          ) {
            return;
          }
          setTyping(true);
          if (typingTimer.current) {
            clearTimeout(typingTimer.current);
          }
          typingTimer.current = setTimeout(
            () => setTyping(false),
            TYPING_SHOWN_MS,
          );
        } else if (event.type === 'error' && event.client_message_id) {
          const clientId = event.client_message_id;
          if (pendingRef.current.some(item => item.clientId === clientId)) {
            markFailed(clientId, event.message);
          }
        }
      }),
    [socket, conversationId, otherId, confirm, markFailed],
  );

  useEffect(
    () => () => {
      if (typingTimer.current) {
        clearTimeout(typingTimer.current);
      }
    },
    [],
  );

  // After a reconnect: fetch what arrived meanwhile and resend what was on its way.
  const ready = load.status === 'ready';
  useEffect(() => {
    if (status !== 'online' || !ready) {
      return;
    }
    const after = messagesRef.current[messagesRef.current.length - 1]?.seq ?? 0;
    chatService
      .messages(conversationId, { after_seq: after, limit: 100 })
      .then(page => setMessages(list => merge(list, page)))
      .catch(() => undefined);
    pendingRef.current
      .filter(item => item.state === 'sending')
      .forEach(deliver);
  }, [status, ready, conversationId, deliver]);

  // Mark what the member has seen as read.
  useEffect(() => {
    if (!otherId || !navigation.isFocused()) {
      return;
    }
    const latest = [...messages]
      .reverse()
      .find(message => message.sender_id === otherId);
    if (!latest || latest.seq <= lastRead.current) {
      return;
    }
    lastRead.current = latest.seq;
    const sent = socket?.send({
      type: 'read',
      conversation_id: conversationId,
      seq: latest.seq,
    });
    if (!sent) {
      chatService
        .markRead(latest.id)
        .then(refreshUnread)
        .catch(() => undefined);
    }
  }, [messages, otherId, socket, conversationId, navigation, refreshUnread]);

  const loadOlder = async () => {
    if (!hasOlder || loadingOlder || !messages.length) {
      return;
    }
    setLoadingOlder(true);
    try {
      const page = await chatService.messages(conversationId, {
        before_seq: messages[0]!.seq,
      });
      setMessages(list => merge(list, page));
      setHasOlder(page.length >= MESSAGES_PER_PAGE);
    } catch (error) {
      setNotice(normalizeApiError(error).message);
    } finally {
      setLoadingOlder(false);
    }
  };

  const changeDraft = (text: string) => {
    setDraft(text);
    const now = Date.now();
    if (text && now - lastTypingSent.current > TYPING_SENT_EVERY_MS) {
      lastTypingSent.current = now;
      socket?.send({ type: 'typing', conversation_id: conversationId });
    }
  };

  const sendText = () => {
    const body = draft.trim();
    if (!body) {
      return;
    }
    setDraft('');
    setNotice(null);
    queue(body, null);
  };

  const sendPhoto = async () => {
    const result = await launchImageLibrary(PHOTO_PICKER);
    const asset = result.assets?.[0];
    if (result.didCancel || !asset?.uri) {
      return;
    }
    setUploading(true);
    setNotice(null);
    try {
      const attachment = await chatService.uploadAttachment(conversationId, {
        uri: asset.uri,
        type: asset.type ?? 'image/jpeg',
        name: asset.fileName ?? 'photo.jpg',
      });
      queue(null, attachment);
    } catch (error) {
      setNotice(normalizeApiError(error).message);
    } finally {
      setUploading(false);
    }
  };

  const confirmDelete = (message: ChatMessage) =>
    Alert.alert('Delete this message?', 'It is removed only for you.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: async () => {
          try {
            await chatService.deleteForMe(message.id);
            setMessages(list => list.filter(item => item.id !== message.id));
            refreshUnread();
          } catch (error) {
            setNotice(normalizeApiError(error).message);
          }
        },
      },
    ]);

  const profileId = conversation?.profile?.id;
  const subtitle = typing
    ? 'typing…'
    : conversation
    ? presenceText(conversation.presence)
    : null;
  useEffect(() => {
    navigation.setOptions({
      // react-navigation's header API takes render functions; ChatHeader is stable.
      // eslint-disable-next-line react/no-unstable-nested-components
      headerTitle: () => (
        <ChatHeader
          name={name}
          subtitle={subtitle}
          onPress={
            profileId
              ? () =>
                  navigation.navigate('ProfileDetail', { id: profileId, name })
              : undefined
          }
        />
      ),
      // eslint-disable-next-line react/no-unstable-nested-components
      headerRight: () => (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Report or block"
          hitSlop={spacing.sm}
          onPress={() => setSafety(shown => !shown)}
        >
          <AppText variant="bodyStrong" color={colors.primary}>
            More
          </AppText>
        </Pressable>
      ),
    });
  }, [navigation, name, subtitle, profileId]);

  if (load.status === 'loading') {
    return <LoadingState message="Loading messages…" />;
  }
  if (load.status === 'closed') {
    return (
      <EmptyState
        title="This chat is closed"
        message="You can chat only with members you are connected with."
        actionLabel="Back"
        onAction={() => navigation.goBack()}
      />
    );
  }
  if (load.status === 'error') {
    return (
      <ErrorState
        title="Could not load messages"
        message={load.message}
        onRetry={() => {
          setLoad({ status: 'loading' });
          loadAll();
        }}
      />
    );
  }

  const rows = [
    ...messages.map(message => ({ key: message.id, message })),
    ...pending.map(item => ({ key: item.clientId, item })),
  ].reverse();

  return (
    <KeyboardAwareView style={styles.screen}>
      {safety && (
        <SafetyPanel
          conversationId={conversationId}
          profileId={profileId}
          name={name}
          onClose={() => setSafety(false)}
          onBlocked={() => navigation.goBack()}
          onReported={() => {
            setSafety(false);
            setNotice('Thank you. Our team will review your report.');
          }}
        />
      )}
      <FlatList
        inverted
        data={rows}
        keyExtractor={row => row.key}
        contentContainerStyle={styles.list}
        onEndReached={loadOlder}
        onEndReachedThreshold={0.3}
        ListFooterComponent={
          loadingOlder ? (
            <AppText variant="caption" color={colors.textSecondary}>
              Loading earlier messages…
            </AppText>
          ) : undefined
        }
        ListEmptyComponent={
          <AppText color={colors.textSecondary} style={styles.empty}>
            Say hello to {name}. Be respectful: messages can be reported.
          </AppText>
        }
        renderItem={({ item: row }) =>
          'message' in row ? (
            <Bubble
              mine={row.message.sender_id !== otherId}
              body={row.message.body}
              attachment={row.message.attachment}
              time={row.message.created_at}
              footer={row.message.status ? TICKS[row.message.status] : null}
              onLongPress={() => confirmDelete(row.message)}
            />
          ) : (
            <Bubble
              mine
              body={row.item.body}
              attachment={row.item.attachment}
              time={row.item.createdAt}
              footer={
                row.item.state === 'sending'
                  ? 'Sending…'
                  : `Not sent: ${row.item.error ?? ''} Tap to retry.`
              }
              failed={row.item.state === 'failed'}
              onPress={
                row.item.state === 'failed' ? () => retry(row.item) : undefined
              }
            />
          )
        }
      />
      {!!notice && (
        <AppText color={colors.primary} style={styles.notice}>
          {notice}
        </AppText>
      )}
      <View style={styles.composer}>
        <View style={styles.messageBox}>
          <View style={styles.grow}>
            <AppTextInput
              label="Message"
              hideLabel
              value={draft}
              onChangeText={changeDraft}
              placeholder={`Message ${name}`}
              multiline
              style={styles.messageInput}
            />
          </View>
          <IconButton
            label="Photo"
            icon={<CameraIcon color={colors.textSecondary} />}
            loading={uploading}
            onPress={sendPhoto}
          />
        </View>
        <IconButton
          label="Send"
          variant="filled"
          icon={<SendIcon color={colors.textInverse} background={colors.primary} />}
          disabled={!draft.trim()}
          onPress={sendText}
        />
      </View>
    </KeyboardAwareView>
  );
}

function ChatHeader({
  name,
  subtitle,
  onPress,
}: {
  name: string;
  subtitle: string | null;
  onPress?: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`View ${name}'s profile`}
      disabled={!onPress}
      onPress={onPress}
    >
      <AppText variant="subheading" numberOfLines={1}>
        {name}
      </AppText>
      {!!subtitle && (
        <AppText variant="caption" color={colors.textSecondary}>
          {subtitle}
        </AppText>
      )}
    </Pressable>
  );
}

function Bubble({
  mine,
  body,
  attachment,
  time,
  footer,
  failed,
  onPress,
  onLongPress,
}: {
  mine: boolean;
  body: string | null;
  attachment: ChatAttachment | null;
  time: string;
  footer: string | null;
  failed?: boolean;
  onPress?: () => void;
  onLongPress?: () => void;
}) {
  const textColor = mine ? colors.textInverse : colors.textPrimary;
  const photoShape = {
    aspectRatio:
      attachment?.width && attachment.height
        ? attachment.width / attachment.height
        : 1,
  };
  const open = attachment
    ? () => Linking.openURL(mediaUrl(attachment.url)).catch(() => undefined)
    : undefined;
  return (
    <Pressable
      onPress={onPress ?? open}
      onLongPress={onLongPress}
      style={[
        styles.bubble,
        mine ? styles.mine : styles.theirs,
        failed && styles.failed,
      ]}
    >
      {attachment?.kind === 'image' && attachment.thumbnail_url && (
        <Image
          accessibilityLabel="Photo"
          source={{ uri: mediaUrl(attachment.thumbnail_url) }}
          style={[styles.photo, photoShape]}
        />
      )}
      {attachment?.kind === 'document' && (
        <AppText variant="bodyStrong" color={textColor}>
          📄 {attachment.file_name}
        </AppText>
      )}
      {!!body && <AppText color={textColor}>{body}</AppText>}
      <AppText
        variant="caption"
        color={mine ? colors.primaryLight : colors.textSecondary}
        style={styles.meta}
      >
        {clockTime(time)}
        {footer ? `  ${footer}` : ''}
      </AppText>
    </Pressable>
  );
}

function SafetyPanel({
  conversationId,
  profileId,
  name,
  onClose,
  onBlocked,
  onReported,
}: {
  conversationId: string;
  profileId?: string;
  name: string;
  onClose: () => void;
  onBlocked: () => void;
  onReported: () => void;
}) {
  const [reason, setReason] = useState<ReportReason | null>(null);
  const [details, setDetails] = useState('');
  const [alsoBlock, setAlsoBlock] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const report = async () => {
    if (!reason) {
      setError('Choose a reason');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await chatService.report(conversationId, {
        reason,
        details,
        block: alsoBlock,
      });
      if (alsoBlock) {
        onBlocked();
      } else {
        onReported();
      }
    } catch (failure) {
      setError(normalizeApiError(failure).message);
      setBusy(false);
    }
  };

  const block = () =>
    Alert.alert(
      `Block ${name}?`,
      'You will not see each other anywhere, and your connection and this chat end. You can unblock later from Profile › Blocked members.',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Block',
          style: 'destructive',
          onPress: async () => {
            if (!profileId) {
              return;
            }
            setBusy(true);
            try {
              await connectionService.block(profileId);
              onBlocked();
            } catch (failure) {
              setError(normalizeApiError(failure).message);
              setBusy(false);
            }
          },
        },
      ],
    );

  return (
    <View style={styles.safety}>
      <AppText variant="subheading">Report this conversation</AppText>
      <ReportReasonField
        kind="conversation"
        value={reason}
        onChange={setReason}
      />
      <AppTextInput
        label="Details (optional)"
        value={details}
        onChangeText={setDetails}
        maxLength={1000}
        multiline
      />
      <Checkbox
        label="Also block this member"
        checked={alsoBlock}
        onChange={setAlsoBlock}
      />
      {!!error && <AppText color={colors.error}>{error}</AppText>}
      <View style={styles.row}>
        <AppButton
          label="Send report"
          style={styles.grow}
          loading={busy}
          disabled={busy}
          onPress={report}
        />
        <AppButton
          label="Close"
          variant="outline"
          style={styles.grow}
          disabled={busy}
          onPress={onClose}
        />
      </View>
      {!!profileId && (
        <AppButton
          label={`Block ${name}`}
          variant="secondary"
          disabled={busy}
          onPress={block}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.background,
  },
  list: {
    padding: spacing.md,
    gap: spacing.sm,
  },
  empty: {
    textAlign: 'center',
    padding: spacing.lg,
  },
  bubble: {
    maxWidth: '80%',
    borderRadius: radius.md,
    padding: spacing.sm,
    gap: spacing.xs,
  },
  mine: {
    alignSelf: 'flex-end',
    backgroundColor: colors.primary,
  },
  theirs: {
    alignSelf: 'flex-start',
    backgroundColor: colors.surface,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: colors.border,
  },
  failed: {
    backgroundColor: colors.error,
  },
  photo: {
    width: spacing.xxl * 4,
    borderRadius: radius.sm,
    backgroundColor: colors.disabledBackground,
  },
  meta: {
    alignSelf: 'flex-end',
  },
  notice: {
    paddingHorizontal: spacing.md,
  },
  composer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: spacing.sm,
    padding: spacing.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
    backgroundColor: colors.surface,
  },
  // A rounded box holding the text and the camera, as chat apps draw it.
  messageBox: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'flex-end',
    minHeight: 48,
    paddingLeft: spacing.xs,
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.lg,
  },
  messageInput: {
    minHeight: 46,
    maxHeight: 120,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.sm,
    borderWidth: 0,
    backgroundColor: 'transparent',
  },
  grow: {
    flex: 1,
  },
  row: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  safety: {
    gap: spacing.sm,
    padding: spacing.md,
    backgroundColor: colors.surface,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
});
