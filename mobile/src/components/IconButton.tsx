import React, { ReactNode } from 'react';
import {
  ActivityIndicator,
  GestureResponderEvent,
  Pressable,
  StyleSheet,
  View,
  ViewStyle,
} from 'react-native';
import { colors, radius, spacing } from '../theme';
import { AppText } from './AppText';

/** 'outline' sits beside an outline or primary AppButton at the same height. */
type IconButtonVariant = 'filled' | 'plain' | 'outline';

interface IconButtonProps {
  /** Read by screen readers; the button shows only its icon. */
  label: string;
  icon: ReactNode;
  onPress: (event: GestureResponderEvent) => void;
  variant?: IconButtonVariant;
  disabled?: boolean;
  loading?: boolean;
  /** A count shown in a red dot on the icon, as for unread notifications. */
  badge?: number;
  style?: ViewStyle;
}

const BADGE_MAX = 99;

/** A round button that shows an icon, like a chat app's send or camera. */
export function IconButton({
  label,
  icon,
  onPress,
  variant = 'plain',
  disabled = false,
  loading = false,
  badge = 0,
  style,
}: IconButtonProps) {
  const isDisabled = disabled || loading;
  const filled = variant === 'filled';

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={badge > 0 ? `${label}, ${badge} unread` : label}
      accessibilityState={{ disabled: isDisabled, busy: loading }}
      disabled={isDisabled}
      onPress={onPress}
      hitSlop={4}
      style={({ pressed }) => [
        styles.base,
        filled && styles.filled,
        variant === 'outline' && styles.outline,
        pressed && (filled ? styles.filledPressed : styles.plainPressed),
        isDisabled && styles.disabled,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator
          color={filled ? colors.textInverse : colors.primary}
        />
      ) : (
        icon
      )}
      {badge > 0 && (
        <View style={styles.badge} importantForAccessibility="no">
          <AppText variant="overline" color={colors.textInverse} style={styles.badgeText}>
            {badge > BADGE_MAX ? `${BADGE_MAX}+` : badge}
          </AppText>
        </View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    width: 48,
    height: 48,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  filled: {
    backgroundColor: colors.primary,
  },
  outline: {
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.primary,
  },
  filledPressed: {
    backgroundColor: colors.primaryDark,
  },
  plainPressed: {
    backgroundColor: colors.primaryLight,
  },
  disabled: {
    opacity: 0.5,
  },
  badge: {
    position: 'absolute',
    top: 4,
    right: 2,
    minWidth: 20,
    height: 20,
    paddingHorizontal: spacing.xs,
    borderRadius: radius.pill,
    backgroundColor: colors.error,
    borderWidth: 2,
    borderColor: colors.background,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badgeText: {
    letterSpacing: 0,
  },
});
