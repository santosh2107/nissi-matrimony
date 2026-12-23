import React from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { colors, radius, spacing } from '../theme';
import { AppText } from './AppText';

interface ChoiceChipsProps<T extends string> {
  label: string;
  options: readonly { value: T; label: string }[];
  value: T | null;
  onChange: (value: T) => void;
  error?: string;
  /** Keep the chips on one line that scrolls sideways instead of wrapping. */
  scroll?: boolean;
  /** Leave the label to screen readers only, where the chips explain themselves. */
  hideLabel?: boolean;
}

/** Single choice from a few short options. */
export function ChoiceChips<T extends string>({
  label,
  options,
  value,
  onChange,
  error,
  scroll = false,
  hideLabel = false,
}: ChoiceChipsProps<T>) {
  const chips = options.map(option => {
    const isSelected = option.value === value;
    return (
      <Pressable
        key={option.value}
        accessibilityRole="radio"
        accessibilityState={{ checked: isSelected }}
        onPress={() => onChange(option.value)}
        style={[styles.chip, isSelected && styles.selected]}>
        <AppText
          variant={isSelected ? 'bodyStrong' : 'body'}
          color={isSelected ? colors.textInverse : colors.textPrimary}>
          {option.label}
        </AppText>
      </Pressable>
    );
  });
  return (
    <View
      style={styles.container}
      accessibilityRole="radiogroup"
      accessibilityLabel={label}>
      {!hideLabel && (
        <AppText variant="caption" color={colors.textSecondary}>
          {label}
        </AppText>
      )}
      {scroll ? (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={styles.scroller}
          contentContainerStyle={styles.scrollRow}>
          {chips}
        </ScrollView>
      ) : (
        <View style={styles.row}>{chips}</View>
      )}
      {!!error && (
        <AppText variant="caption" color={colors.error}>
          {error}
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
  // Runs to the screen edges (past the screen padding) so chips slide out of view, not get cut.
  scroller: {
    marginHorizontal: -spacing.md,
  },
  scrollRow: {
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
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
  // The one chosen option is filled, so the choice reads at a glance.
  selected: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
});
