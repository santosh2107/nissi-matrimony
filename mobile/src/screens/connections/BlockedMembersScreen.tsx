import React, { useCallback, useEffect, useState } from 'react';
import { FlatList, StyleSheet, View } from 'react-native';
import {
  AppButton,
  AppText,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../components';
import {
  BlockedMember,
  connectionService,
  normalizeApiError,
} from '../../services/api';
import { colors, spacing } from '../../theme';

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; members: BlockedMember[] };

/** Members the member has blocked, with a way to unblock each. */
export function BlockedMembersScreen() {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [working, setWorking] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setState({ status: 'ready', members: await connectionService.blocked() });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const unblock = async (member: BlockedMember) => {
    setWorking(member.id);
    setNotice(null);
    try {
      await connectionService.unblock(member.id);
      setNotice(
        `${
          member.full_name ?? 'The member'
        } is unblocked. An earlier connection is not restored.`,
      );
      await load();
    } catch (error) {
      setNotice(normalizeApiError(error).message);
    } finally {
      setWorking(null);
    }
  };

  if (state.status === 'loading') {
    return <LoadingState message="Loading blocked members…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load blocked members"
        message={state.message}
        onRetry={load}
      />
    );
  }

  return (
    <FlatList
      data={state.members}
      keyExtractor={member => member.id}
      contentContainerStyle={styles.list}
      ListHeaderComponent={
        <View style={styles.header}>
          <AppText variant="displayMd">Blocked members</AppText>
          <AppText variant="caption" color={colors.textSecondary}>
            You and the members you block cannot see or contact each other.
          </AppText>
          {!!notice && <AppText color={colors.primary}>{notice}</AppText>}
        </View>
      }
      ListEmptyComponent={
        <EmptyState
          title="No blocked members"
          message="You can block a member from their profile."
        />
      }
      renderItem={({ item }) => (
        <Card style={styles.row}>
          <View style={styles.name}>
            <AppText variant="subheading">{item.full_name ?? 'Member'}</AppText>
            {!!item.profile_id && (
              <AppText variant="caption" color={colors.textSecondary}>
                Profile ID {item.profile_id}
              </AppText>
            )}
          </View>
          <AppButton
            label="Unblock"
            variant="outline"
            loading={working === item.id}
            disabled={working !== null}
            onPress={() => unblock(item)}
          />
        </Card>
      )}
      ItemSeparatorComponent={Separator}
    />
  );
}

function Separator() {
  return <View style={styles.separator} />;
}

const styles = StyleSheet.create({
  list: {
    padding: spacing.lg,
    flexGrow: 1,
  },
  header: {
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
  },
  name: {
    flex: 1,
    gap: spacing.xs,
  },
  separator: {
    height: spacing.sm,
  },
});
