import React, { useState } from 'react';
import { FlatList, Modal, Pressable, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { colors, radius, spacing } from '../theme';
import { AppButton } from './AppButton';
import { AppText } from './AppText';

interface SelectFieldProps<T extends string> {
  label: string;
  options: readonly { value: T; label: string }[];
  value: T | null;
  onChange: (value: T | null) => void;
  placeholder?: string;
  error?: string;
  /** Offers "Not specified", which clears the value. */
  clearable?: boolean;
}

/** One choice from a long list, picked from a full-screen sheet. */
export function SelectField<T extends string>({
  label,
  options,
  value,
  onChange,
  placeholder = 'Select',
  error,
  clearable = false,
}: SelectFieldProps<T>) {
  const [open, setOpen] = useState(false);
  const selected = options.find(option => option.value === value);

  const choose = (next: T | null) => {
    onChange(next);
    setOpen(false);
  };

  return (
    <View style={styles.container}>
      <AppText variant="caption" color={colors.textSecondary}>
        {label}
      </AppText>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityValue={{ text: selected?.label ?? placeholder }}
        onPress={() => setOpen(true)}
        style={[styles.field, !!error && styles.invalid]}>
        <AppText color={selected ? colors.textPrimary : colors.textDisabled}>
          {selected?.label ?? placeholder}
        </AppText>
        <AppText color={colors.textSecondary}>▾</AppText>
      </Pressable>
      {!!error && (
        <AppText variant="caption" color={colors.error}>
          {error}
        </AppText>
      )}
      <Modal
        visible={open}
        animationType="slide"
        onRequestClose={() => setOpen(false)}>
        <SafeAreaView style={styles.sheet}>
          <AppText variant="heading" style={styles.sheetTitle}>
            {label}
          </AppText>
          <FlatList
            data={options}
            keyExtractor={option => option.value}
            initialScrollIndex={Math.max(
              options.findIndex(option => option.value === value),
              0,
            )}
            getItemLayout={(_, index) => ({
              length: ROW_HEIGHT,
              offset: ROW_HEIGHT * index,
              index,
            })}
            ListHeaderComponent={
              clearable ? (
                <Option
                  label="Not specified"
                  selected={value === null}
                  onPress={() => choose(null)}
                />
              ) : undefined
            }
            renderItem={({ item }) => (
              <Option
                label={item.label}
                selected={item.value === value}
                onPress={() => choose(item.value)}
              />
            )}
          />
          <AppButton
            label="Cancel"
            variant="outline"
            onPress={() => setOpen(false)}
            style={styles.cancel}
          />
        </SafeAreaView>
      </Modal>
    </View>
  );
}

const ROW_HEIGHT = 52;

function Option({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityState={{ checked: selected }}
      onPress={onPress}
      style={[styles.option, selected && styles.optionSelected]}>
      <AppText color={selected ? colors.primary : colors.textPrimary}>
        {label}
      </AppText>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: spacing.xs,
  },
  field: {
    minHeight: 48,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
  },
  invalid: {
    borderColor: colors.error,
  },
  sheet: {
    flex: 1,
    backgroundColor: colors.background,
  },
  sheetTitle: {
    padding: spacing.lg,
  },
  option: {
    height: ROW_HEIGHT,
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
    borderBottomWidth: 1,
    borderBottomColor: colors.divider,
  },
  optionSelected: {
    backgroundColor: colors.primaryLight,
  },
  cancel: {
    margin: spacing.lg,
  },
});
