import React, { useState } from 'react';
import { StyleSheet, TextInput, TextInputProps, View } from 'react-native';
import { colors, radius, spacing, typography } from '../theme';
import { AppText } from './AppText';

interface AppTextInputProps extends TextInputProps {
  label: string;
  /** Validation message; replaces the helper text and marks the field invalid. */
  error?: string;
  helperText?: string;
  /** Show no label above the field (it is still read by screen readers). */
  hideLabel?: boolean;
}

export function AppTextInput({
  label,
  hideLabel = false,
  error,
  helperText,
  editable = true,
  style,
  onFocus,
  onBlur,
  ...rest
}: AppTextInputProps) {
  const [isFocused, setFocused] = useState(false);
  const message = error ?? helperText;

  return (
    <View style={styles.container}>
      {!hideLabel && (
        <AppText variant="caption" color={colors.textSecondary}>
          {label}
        </AppText>
      )}
      <TextInput
        {...rest}
        accessibilityLabel={label}
        accessibilityHint={message}
        editable={editable}
        placeholderTextColor={colors.textDisabled}
        onFocus={event => {
          setFocused(true);
          onFocus?.(event);
        }}
        onBlur={event => {
          setFocused(false);
          onBlur?.(event);
        }}
        style={[
          styles.input,
          isFocused && styles.focused,
          !!error && styles.invalid,
          !editable && styles.disabled,
          style,
        ]}
      />
      {!!message && (
        <AppText
          variant="caption"
          color={error ? colors.error : colors.textSecondary}
          accessibilityLiveRegion={error ? 'polite' : 'none'}>
          {message}
        </AppText>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: spacing.xs,
  },
  input: {
    ...typography.body,
    // A fixed line height clips single-line Android inputs.
    lineHeight: undefined,
    minHeight: 48,
    paddingHorizontal: spacing.md,
    color: colors.textPrimary,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
  },
  focused: {
    borderColor: colors.primary,
  },
  invalid: {
    borderColor: colors.error,
  },
  disabled: {
    color: colors.textDisabled,
    backgroundColor: colors.disabledBackground,
  },
});
