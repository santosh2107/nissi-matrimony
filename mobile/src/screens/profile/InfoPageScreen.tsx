import React, { useCallback, useEffect, useState } from 'react';
import { Linking, ScrollView, StyleSheet } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../components';
import { ProfileStackParamList } from '../../navigation/types';
import {
  AppConfig,
  contentService,
  InfoPage,
  normalizeApiError,
} from '../../services/api';
import { colors, spacing } from '../../theme';

type Props = NativeStackScreenProps<ProfileStackParamList, 'InfoPage'>;

type State =
  | { status: 'loading' }
  | { status: 'missing' }
  | { status: 'error'; message: string }
  | { status: 'ready'; page: InfoPage };

/** About, FAQs, terms, privacy and contact pages, written by staff in the admin panel. */
export function InfoPageScreen({ route }: Props) {
  const { slug, title } = route.params;
  const [state, setState] = useState<State>({ status: 'loading' });
  const [support, setSupport] = useState<AppConfig | null>(null);

  const load = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      setState({ status: 'ready', page: await contentService.page(slug) });
    } catch (error) {
      const problem = normalizeApiError(error);
      setState(
        problem.code === 'NOT_FOUND'
          ? { status: 'missing' }
          : { status: 'error', message: problem.message },
      );
    }
  }, [slug]);

  useEffect(() => {
    load();
    if (slug === 'contact') {
      contentService
        .appConfig()
        .then(setSupport)
        .catch(() => undefined);
    }
  }, [load, slug]);

  const contact =
    support && (support.support_email || support.support_phone) ? (
      <Card style={styles.contact}>
        <AppText variant="subheading">Support</AppText>
        {support.support_email ? (
          <AppButton
            label={support.support_email}
            variant="outline"
            onPress={() => Linking.openURL(`mailto:${support.support_email}`)}
          />
        ) : null}
        {support.support_phone ? (
          <AppButton
            label={support.support_phone}
            variant="outline"
            onPress={() => Linking.openURL(`tel:${support.support_phone}`)}
          />
        ) : null}
      </Card>
    ) : null;

  if (state.status === 'loading') {
    return <LoadingState />;
  }
  if (state.status === 'error') {
    return <ErrorState message={state.message} onRetry={load} />;
  }
  if (state.status === 'missing') {
    return (
      <ScrollView contentContainerStyle={styles.content}>
        <EmptyState
          title={title}
          message="This page is not available yet. Please check again later."
        />
        {contact}
      </ScrollView>
    );
  }
  const paragraphs = state.page.body.split(/\n\s*\n/).filter(Boolean);
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <AppText variant="displayMd">{state.page.title}</AppText>
      {paragraphs.map((paragraph, index) => (
        <AppText key={index}>{paragraph.trim()}</AppText>
      ))}
      {contact}
      <AppText variant="caption" color={colors.textSecondary}>
        Updated {new Date(state.page.updated_at).toLocaleDateString()}
      </AppText>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: spacing.lg, gap: spacing.md },
  contact: { gap: spacing.sm },
});
