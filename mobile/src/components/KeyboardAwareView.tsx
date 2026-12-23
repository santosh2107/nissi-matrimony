import React, { PropsWithChildren, useCallback, useEffect, useRef, useState } from 'react';
import {
  Keyboard,
  KeyboardEvent,
  Platform,
  StyleProp,
  View,
  ViewStyle,
} from 'react-native';

interface KeyboardAwareViewProps extends PropsWithChildren {
  style?: StyleProp<ViewStyle>;
}

/**
 * Keeps its bottom edge (a chat composer, say) above the keyboard.
 *
 * KeyboardAvoidingView measures itself inside its parent, so a header above
 * it or a tab bar below it throws the sum off, and Android's edge-to-edge
 * window does not shrink for the keyboard. This view measures where it really
 * sits on the screen and pads its bottom by exactly as much as the keyboard
 * covers.
 */
export function KeyboardAwareView({ style, children }: KeyboardAwareViewProps) {
  const view = useRef<React.ComponentRef<typeof View>>(null);
  const keyboardTop = useRef<number | null>(null);
  const [inset, setInset] = useState(0);

  const measure = useCallback(() => {
    const top = keyboardTop.current;
    if (top === null) {
      setInset(0);
      return;
    }
    view.current?.measureInWindow((_x, y, _width, height) => {
      setInset(Math.max(0, y + height - top));
    });
  }, []);

  useEffect(() => {
    const ios = Platform.OS === 'ios';
    const show = Keyboard.addListener(
      ios ? 'keyboardWillShow' : 'keyboardDidShow',
      (event: KeyboardEvent) => {
        keyboardTop.current = event.endCoordinates.screenY;
        measure();
      },
    );
    const hide = Keyboard.addListener(
      ios ? 'keyboardWillHide' : 'keyboardDidHide',
      () => {
        keyboardTop.current = null;
        measure();
      },
    );
    return () => {
      show.remove();
      hide.remove();
    };
  }, [measure]);

  return (
    <View
      ref={view}
      // The padding changes what is inside, not this view's frame, so
      // measuring again on layout (rotation, a banner) cannot loop.
      onLayout={measure}
      style={[style, { paddingBottom: inset }]}
    >
      {children}
    </View>
  );
}
