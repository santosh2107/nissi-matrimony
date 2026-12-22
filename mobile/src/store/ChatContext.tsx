import React, {
  createContext,
  PropsWithChildren,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { AppState } from 'react-native';
import { chatService } from '../services/api/chatService';
import { ChatSocket } from '../services/api/chatSocket';
import { SocketStatus } from '../services/api/chatTypes';

interface ChatValue {
  socket: ChatSocket | null;
  status: SocketStatus;
  unreadTotal: number;
  refreshUnread: () => void;
}

const OUTSIDE: ChatValue = {
  socket: null,
  status: 'offline',
  unreadTotal: 0,
  refreshUnread: () => undefined,
};

const ChatContext = createContext<ChatValue>(OUTSIDE);

/**
 * Keeps the chat connection open while the app is in the foreground and the
 * unread count for the tab badge up to date.
 */
export function ChatProvider({
  children,
  socket,
}: PropsWithChildren<{ socket?: ChatSocket }>) {
  const [instance] = useState(() => socket ?? new ChatSocket());
  const [status, setStatus] = useState<SocketStatus>(instance.status);
  const [unreadTotal, setUnreadTotal] = useState(0);

  const refreshUnread = useCallback(() => {
    chatService
      .conversations()
      .then(list => setUnreadTotal(list.unreadTotal))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    const stopStatus = instance.onStatus(next => {
      setStatus(next);
      if (next === 'online') {
        refreshUnread();
      }
    });
    const stopEvents = instance.subscribe(event => {
      // A message for this member (status is only set on their own messages),
      // or reading on any of their devices, changes the count.
      const arrived = event.type === 'message' && !event.message.status;
      const read = event.type === 'receipt' && event.status === 'read';
      if (arrived || read) {
        refreshUnread();
      }
    });
    instance.start();
    refreshUnread();
    const appState = AppState.addEventListener('change', state => {
      if (state === 'active') {
        instance.start();
      } else if (state === 'background') {
        instance.stop();
      }
    });
    return () => {
      appState.remove();
      stopEvents();
      stopStatus();
      instance.stop();
    };
  }, [instance, refreshUnread]);

  const value = useMemo(
    () => ({ socket: instance, status, unreadTotal, refreshUnread }),
    [instance, status, unreadTotal, refreshUnread],
  );
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

/** Outside a ChatProvider there is no connection: screens use the API only. */
export function useChat(): ChatValue {
  return useContext(ChatContext);
}
