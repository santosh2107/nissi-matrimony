/**
 * @format
 */

import React from 'react';
import { AxiosError, AxiosResponse } from 'axios';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { AppButton, AppTextInput, IconButton } from '../components';
import { ChatNavigator } from '../navigation/ChatNavigator';
import {
  apiClient,
  ChatMessage,
  ChatSocket,
  chatSocketUrl,
  Conversation,
  startSession,
} from '../services/api';
import { SocketLike } from '../services/api/chatSocket';
import * as session from '../services/api/session';
import { ChatProvider } from '../store/ChatContext';
import { colors } from '../theme';

const { act } = ReactTestRenderer;

const ME = 'u-me';
const HER = 'u-her';

class FakeSocket implements SocketLike {
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onerror: (() => void) | null = null;
  sent: Record<string, unknown>[] = [];
  closed = false;

  constructor(readonly url: string) {}

  send(data: string) {
    this.sent.push(JSON.parse(data));
  }

  close() {
    this.closed = true;
  }

  receive(frame: object) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }

  sentOfType(type: string) {
    return this.sent.filter(frame => frame.type === type);
  }
}

let sockets: FakeSocket[] = [];
const latest = () => sockets[sockets.length - 1]!;
const makeSocket = () =>
  new ChatSocket(url => {
    const socket = new FakeSocket(url);
    sockets.push(socket);
    return socket;
  });

function message(seq: number, overrides: Partial<ChatMessage> = {}) {
  return {
    id: `msg-${seq}`,
    conversation_id: 'c-1',
    sender_id: HER,
    client_message_id: `m-client-${seq}`,
    seq,
    kind: 'text',
    body: `Message ${seq}`,
    attachment: null,
    status: null,
    created_at: '2026-12-22T10:00:00Z',
    ...overrides,
  } as ChatMessage;
}

const CONVERSATION: Conversation = {
  id: 'c-1',
  other_user_id: HER,
  profile: {
    id: 'p-2',
    profile_id: 'NM100002',
    full_name: 'Asha Thomas',
    age: 27,
    height_cm: null,
    marital_status: null,
    religion: null,
    mother_tongue: null,
    city: null,
    state: null,
    country: null,
    education: null,
    occupation: null,
    photo_url: null,
    active_recently: false,
    id_verified: false,
    is_new: false,
  },
  last_message: message(1),
  unread_count: 1,
  presence: { online: true, last_seen_at: null },
  read_up_to_seq: 0,
};

let app: ReactTestRenderer.ReactTestRenderer;
type Rendered = ReturnType<ReactTestRenderer.ReactTestRenderer['toJSON']>;

const screenText = () => {
  const parts: string[] = [];
  const walk = (node: Rendered | string): void => {
    if (!node) {
      return;
    }
    if (typeof node === 'string') {
      parts.push(node);
    } else if (Array.isArray(node)) {
      node.forEach(walk);
    } else {
      (node.children ?? []).forEach(walk);
    }
  };
  walk(app.toJSON());
  return parts.join('');
};

const ok = (data: unknown, meta: object = {}) => ({ data: { data, meta } });

function apiError(status: number, code: string, text: string) {
  return new AxiosError('failed', String(status), undefined, undefined, {
    status,
    data: { success: false, data: null, error: { code, message: text } },
  } as AxiosResponse);
}

function mockApi(history: ChatMessage[] = [message(1)]) {
  return jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/conversations') {
      return ok([CONVERSATION], { unread_total: 1 });
    }
    if (path === '/conversations/c-1') {
      return ok(CONVERSATION);
    }
    if (path === '/conversations/c-1/messages') {
      return ok(history);
    }
    throw new Error(`unexpected GET ${path}`);
  });
}

async function render(socket: ChatSocket) {
  await act(async () => {
    app = ReactTestRenderer.create(
      <ChatProvider socket={socket}>
        <NavigationContainer>
          <ChatNavigator />
        </NavigationContainer>
      </ChatProvider>,
    );
  });
}

type Node = ReactTestRenderer.ReactTestInstance;

/** Pressable components (not their inner views) that match. */
function pressables(test: (node: Node) => boolean): Node[] {
  const found = app.root.findAll(
    node =>
      typeof node.type !== 'string' &&
      typeof node.props.onPress === 'function' &&
      test(node),
  );
  expect(found.length).toBeGreaterThan(0);
  return found;
}

async function openConversation() {
  const [row] = pressables(
    node => node.props.accessibilityLabel === 'Conversation with Asha Thomas',
  );
  await act(async () => row.props.onPress());
}

async function typeText(text: string) {
  const input = app.root
    .findAllByType(AppTextInput)
    .find(node => node.props.label === 'Message')!;
  await act(async () => input.props.onChangeText(text));
}

async function press(label: string) {
  const found = [
    ...app.root.findAllByType(AppButton),
    ...app.root.findAllByType(IconButton),
  ].filter(node => node.props.label === label);
  await act(async () => found[found.length - 1]!.props.onPress());
}

/** Opens the fake socket and signs it in, as the server would. */
async function connect() {
  await act(async () => {
    latest().onopen?.();
    latest().receive({ type: 'ready', user_id: ME });
  });
}

beforeEach(async () => {
  jest.useFakeTimers();
  jest.restoreAllMocks();
  sockets = [];
  await startSession({
    access_token: 'access-1',
    refresh_token: 'refresh-1',
  } as never);
});

afterEach(async () => {
  await act(async () => app?.unmount());
  jest.useRealTimers();
});

test('the socket signs in with its first frame and reconnects', async () => {
  const refresh = jest
    .spyOn(session, 'refreshSession')
    .mockResolvedValue({ access_token: 'access-2' } as never);
  const socket = makeSocket();
  const statuses: string[] = [];
  socket.onStatus(status => statuses.push(status));
  socket.start();

  expect(chatSocketUrl('http://10.0.2.2:8000/api/v1')).toBe(
    'ws://10.0.2.2:8000/api/v1/ws/chat',
  );
  expect(latest().url).toMatch(/\/ws\/chat$/);
  expect(latest().url).not.toContain('access-1');
  expect(socket.send({ type: 'ping' })).toBe(false); // Not signed in yet.
  latest().onopen?.();
  expect(latest().sent).toEqual([{ type: 'auth', token: 'access-1' }]);
  latest().receive({ type: 'ready', user_id: ME });
  expect(socket.status).toBe('online');
  jest.advanceTimersByTime(25000);
  expect(latest().sentOfType('ping')).toHaveLength(1);

  // A dropped connection comes back after a wait.
  latest().onclose?.({ code: 1006 });
  expect(socket.status).toBe('offline');
  expect(sockets).toHaveLength(1);
  jest.advanceTimersByTime(1000);
  expect(sockets).toHaveLength(2);

  // An expired token is refreshed before trying again.
  latest().onclose?.({ code: 4401 });
  await act(async () => undefined);
  expect(refresh).toHaveBeenCalled();
  jest.advanceTimersByTime(0);
  expect(sockets).toHaveLength(3);

  socket.stop();
  expect(latest().closed).toBe(true);
  expect(statuses).toContain('connecting');
  jest.advanceTimersByTime(60000);
  expect(sockets).toHaveLength(3);
});

test('conversations list, live messages, receipts and typing', async () => {
  mockApi();
  const socket = makeSocket();
  await render(socket);
  await connect();
  expect(screenText()).toContain('Asha Thomas');
  expect(screenText()).toContain('Message 1');

  await openConversation();
  expect(screenText()).toContain('Message 1');
  expect(screenText()).toContain('Online');
  // Opening the conversation reads her message.
  expect(latest().sentOfType('read')).toEqual([
    { type: 'read', conversation_id: 'c-1', seq: 1 },
  ]);

  await typeText('Hello Asha');
  expect(latest().sentOfType('typing')).toHaveLength(1);
  await press('Send');
  const [sent] = latest().sentOfType('send');
  expect(sent).toMatchObject({
    conversation_id: 'c-1',
    body: 'Hello Asha',
    attachment_id: null,
  });
  expect(screenText()).toContain('Sending…');

  const mine = message(2, {
    sender_id: ME,
    body: 'Hello Asha',
    client_message_id: sent!.client_message_id as string,
    status: 'sent',
  });
  await act(async () =>
    latest().receive({
      type: 'ack',
      client_message_id: mine.client_message_id,
      message: mine,
    }),
  );
  expect(screenText()).not.toContain('Sending…');
  expect(screenText()).toContain('✓');

  await act(async () =>
    latest().receive({ type: 'typing', conversation_id: 'c-1', user_id: HER }),
  );
  expect(screenText()).toContain('typing…');
  await act(async () =>
    latest().receive({
      type: 'receipt',
      conversation_id: 'c-1',
      user_id: HER,
      status: 'read',
      up_to_seq: 2,
    }),
  );
  expect(screenText()).toContain('✓✓ Read');

  await act(async () =>
    latest().receive({ type: 'message', message: message(3) }),
  );
  expect(screenText()).toContain('Message 3');
  expect(screenText()).not.toContain('typing…');
  expect(latest().sentOfType('read').pop()).toEqual({
    type: 'read',
    conversation_id: 'c-1',
    seq: 3,
  });
});

test('without the socket, messages go through the API and can be retried', async () => {
  mockApi([]);
  const post = jest
    .spyOn(apiClient, 'post')
    .mockRejectedValueOnce(
      apiError(429, 'RATE_LIMITED', 'Too many messages. Wait a moment'),
    )
    .mockImplementation(async (_path, body) =>
      ok(
        message(1, {
          sender_id: ME,
          body: 'Hi',
          status: 'sent',
          client_message_id: (body as { client_message_id: string })
            .client_message_id,
        }),
      ),
    );
  await render(makeSocket()); // Never connects.
  await openConversation();
  expect(screenText()).toContain('Say hello to Asha Thomas');

  await typeText('Hi');
  await press('Send');
  expect(screenText()).toContain('Not sent: Too many messages');
  const first = post.mock.calls[0]![1] as { client_message_id: string };

  const [retry] = pressables(node =>
    // The failed bubble.
    String(JSON.stringify(node.props.style)).includes(colors.error),
  );
  await act(async () => retry.props.onPress());
  // The retry reuses the id, so the server cannot save it twice.
  expect(post.mock.calls[1]![1]).toMatchObject({
    client_message_id: first.client_message_id,
  });
  expect(screenText()).not.toContain('Not sent');
  expect(screenText()).toContain('Hi');
});

test('a conversation that is no longer allowed shows as closed', async () => {
  jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/conversations') {
      return ok([CONVERSATION], { unread_total: 1 });
    }
    throw apiError(403, 'NOT_CONNECTED', 'You can do this once connected');
  });
  await render(makeSocket());
  await openConversation();
  expect(screenText()).toContain('This chat is closed');
});

test('no conversations shows how to start one', async () => {
  jest.spyOn(apiClient, 'get').mockResolvedValue(ok([], { unread_total: 0 }));
  await render(makeSocket());
  expect(screenText()).toContain('No conversations yet');
});
