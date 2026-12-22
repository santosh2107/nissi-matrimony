import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { colors, radius, spacing } from '../theme';
import { AppText } from './AppText';

interface MultiChoiceChipsProps<T extends string> {
  label: string;
  options: readonly { value: T; label: string }[];
  value: T[];
  onChange: (value: T[]) => void;
  helperText?: string;
}

/** Any number of choices from a few short options. */
export function MultiChoiceChips<T extends string>({
  label,
  options,
  value,
  onChange,
  helperText,
}: MultiChoiceChipsProps<T>) {
  const toggle = (option: T) =>
    onChange(
      value.includes(option)
        ? value.filter(item => item !== option)
        : [...value, option],
    );

  return (
    <View style={styles.container} accessibilityLabel={label}>
      <AppText variant="caption" color={colors.textSecondary}>
        {label}
      </AppText>
      <View style={styles.row}>
        {options.map(option => {
          const isSelected = value.includes(option.value);
          return (
            <Pressable
              key={option.value}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: isSelected }}
              onPress={() => toggle(option.value)}
              style={[styles.chip, isSelected && styles.selected]}>
              <AppText color={isSelected ? colors.primary : colors.textPrimary}>
                {isSelected ? `✓ ${option.label}` : option.label}
              </AppText>
            </Pressable>
          );
        })}
      </View>
      {!!helperText && (
        <AppText variant="caption" color={colors.textSecondary}>
          {helperText}
        </AppText>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: spacing.xs,
  },
  row: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
  },
  chip: {
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: spacing.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.pill,
  },
  selected: {
    backgroundColor: colors.primaryLight,
    borderColor: colors.primary,
  },
});
