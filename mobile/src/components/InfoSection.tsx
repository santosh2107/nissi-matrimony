import React from 'react';
import { StyleSheet, View } from 'react-native';
import { colors, spacing } from '../theme';
import { AppText } from './AppText';
import { Card } from './Card';

export type InfoRow = [string, string | number | null | undefined];

interface InfoSectionProps {
  title: string;
  rows: InfoRow[];
}

/** A titled card of label and value rows; empty values are left out. */
export function InfoSection({ title, rows }: InfoSectionProps) {
  const filled = rows.filter(
    ([, value]) => value !== null && value !== undefined && value !== '',
  );
  if (filled.length === 0) {
    return null;
  }
  return (
    <Card style={styles.section}>
      <AppText variant="subheading">{title}</AppText>
      {filled.map(([label, value]) => (
        <View key={label} style={styles.row}>
          <AppText variant="caption" color={colors.textSecondary}>
            {label}
          </AppText>
          <AppText style={styles.value}>{String(value)}</AppText>
        </View>
      ))}
    </Card>
  );
}

const styles = StyleSheet.create({
  section: {
    gap: spacing.sm,
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: spacing.md,
  },
  value: {
    flexShrink: 1,
    textAlign: 'right',
  },
});
