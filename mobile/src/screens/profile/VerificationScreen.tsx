import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import {
  ImageLibraryOptions,
  launchImageLibrary,
} from 'react-native-image-picker';
import {
  AppButton,
  AppText,
  Card,
  ChoiceChips,
  ErrorState,
  LoadingState,
} from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import {
  DocumentType,
  normalizeApiError,
  PickedDocument,
  VerificationOverview,
  verificationService,
} from '../../services/api';
import { colors, spacing } from '../../theme';
import { formErrorOf } from './StepLayout';

const DOCUMENT_LABELS: Record<DocumentType, string> = {
  passport: 'Passport',
  driving_licence: 'Driving licence',
  voter_id: 'Voter ID',
  pan_card: 'PAN card',
  other_government_id: 'Other government ID',
};

/** Large enough to read the document, small enough for mobile data. */
const PICKER_OPTIONS: ImageLibraryOptions = {
  mediaType: 'photo',
  maxWidth: 2400,
  maxHeight: 2400,
  quality: 0.9,
  selectionLimit: 1,
};

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; overview: VerificationOverview };

/** Phone, email and optional identity verification, with resubmission. */
export function VerificationScreen() {
  const [state, setState] = useState<State>({ status: 'loading' });

  const load = useCallback(async () => {
    try {
      setState({ status: 'ready', overview: await verificationService.mine() });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (state.status === 'loading') {
    return <LoadingState message="Loading verification…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load verification"
        message={state.message}
        onRetry={load}
      />
    );
  }

  const { overview } = state;
  return (
    <SafeAreaView edges={['left', 'right']} style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <AppText variant="displayMd">Verification</AppText>
        <Card style={styles.card}>
          <Check label="Mobile number" done={overview.phone_verified} />
          <Check label="Email address" done={overview.email_verified} />
          <Check label="Identity document" done={overview.id_verified} />
        </Card>
        <IdStatus overview={overview} />
        {overview.can_submit && (
          <SubmitDocument types={overview.document_types} onSubmitted={load} />
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

function Check({ label, done }: { label: string; done: boolean }) {
  return (
    <View style={styles.check}>
      <AppText>{label}</AppText>
      <AppText
        variant="bodyStrong"
        color={done ? colors.success : colors.textSecondary}
      >
        {done ? 'Verified' : 'Not verified'}
      </AppText>
    </View>
  );
}

function IdStatus({ overview }: { overview: VerificationOverview }) {
  const request = overview.id_verification;
  if (overview.id_verified) {
    return (
      <Card style={styles.card}>
        <AppText variant="subheading">Your identity is verified</AppText>
        <AppText color={colors.textSecondary}>
          Members see an “ID verified” badge on your profile. Your document has
          been or will soon be deleted.
        </AppText>
      </Card>
    );
  }
  if (request?.status === 'pending') {
    return (
      <Card style={styles.card}>
        <AppText variant="subheading">Waiting for review</AppText>
        <AppText color={colors.textSecondary}>
          Your {DOCUMENT_LABELS[request.document_type].toLowerCase()} is with
          our team. We will update this page once it is checked.
        </AppText>
      </Card>
    );
  }
  if (request?.status === 'rejected') {
    return (
      <Card style={styles.card}>
        <AppText variant="subheading" color={colors.error}>
          Not verified
        </AppText>
        <AppText>{request.rejection_reason}</AppText>
        <AppText variant="caption" color={colors.textSecondary}>
          You can send another document below.
        </AppText>
      </Card>
    );
  }
  return (
    <Card style={styles.card}>
      <AppText variant="subheading">Verify your identity (optional)</AppText>
      <AppText color={colors.textSecondary}>
        Send a photo of a government ID. Only our verification team sees it, and
        it is deleted after they decide. Aadhaar is not needed.
      </AppText>
    </Card>
  );
}

function SubmitDocument({
  types,
  onSubmitted,
}: {
  types: DocumentType[];
  onSubmitted: () => Promise<void>;
}) {
  const [documentType, setDocumentType] = useState<DocumentType | null>(null);
  const [front, setFront] = useState<PickedDocument | null>(null);
  const [back, setBack] = useState<PickedDocument | null>(null);
  const [missing, setMissing] = useState<string | null>(null);
  const { submit, isSubmitting, errors } = useSubmit();

  const pick = async (side: 'front' | 'back') => {
    const result = await launchImageLibrary(PICKER_OPTIONS);
    const asset = result.assets?.[0];
    if (result.didCancel || !asset?.uri) {
      return;
    }
    const picked = {
      uri: asset.uri,
      type: asset.type ?? 'image/jpeg',
      name: asset.fileName ?? `${side}.jpg`,
    };
    (side === 'front' ? setFront : setBack)(picked);
  };

  const send = () => {
    if (!documentType || !front) {
      setMissing('Choose the document type and add a photo of the front');
      return;
    }
    setMissing(null);
    submit(async () => {
      await verificationService.submit(documentType, front, back);
      await onSubmitted();
    });
  };

  const error = missing ?? formErrorOf(errors);
  return (
    <Card style={styles.card}>
      <ChoiceChips
        label="Document"
        options={types.map(type => ({
          value: type,
          label: DOCUMENT_LABELS[type],
        }))}
        value={documentType}
        onChange={setDocumentType}
      />
      <AppButton
        label={front ? 'Front added · Change' : 'Add photo of the front'}
        variant="outline"
        disabled={isSubmitting}
        onPress={() => pick('front')}
      />
      <AppButton
        label={back ? 'Back added · Change' : 'Add photo of the back (if any)'}
        variant="outline"
        disabled={isSubmitting}
        onPress={() => pick('back')}
      />
      {!!error && <AppText color={colors.error}>{error}</AppText>}
      <AppButton
        label="Send for verification"
        loading={isSubmitting}
        disabled={isSubmitting}
        onPress={send}
      />
    </Card>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.md,
    gap: spacing.md,
  },
  card: {
    gap: spacing.sm,
  },
  check: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
});
