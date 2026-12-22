import React from 'react';
import { Alert, Image, StyleSheet, View } from 'react-native';
import {
  ImageLibraryOptions,
  launchImageLibrary,
} from 'react-native-image-picker';
import { AppButton, AppText, Card, EmptyState } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import {
  mediaUrl,
  Profile,
  ProfilePhoto,
  profileService,
} from '../../services/api';
import { useProfile } from '../../store/ProfileContext';
import { colors, radius, spacing } from '../../theme';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

/** Resized on the phone first, so uploads stay small on mobile data. */
const PICKER_OPTIONS: ImageLibraryOptions = {
  mediaType: 'photo',
  maxWidth: 2000,
  maxHeight: 2000,
  quality: 0.8,
  selectionLimit: 1,
};

export function PhotosScreen(props: StepProps<'Photos'>) {
  const { proceed, wizard } = useStep(props);
  const { profile, setProfile } = useProfile();
  const { submit, isSubmitting, errors } = useSubmit();

  const run = (request: () => Promise<Profile>) =>
    submit(async () => setProfile(await request()));

  const addPhoto = async () => {
    const result = await launchImageLibrary(PICKER_OPTIONS);
    const asset = result.assets?.[0];
    if (result.didCancel || !asset?.uri) {
      return;
    }
    run(() =>
      profileService.uploadPhoto({
        uri: asset.uri as string,
        type: asset.type ?? 'image/jpeg',
        name: asset.fileName ?? 'photo.jpg',
      }),
    );
  };

  const move = (index: number, offset: number) => {
    const ids = profile.photos.map(photo => photo.id);
    const [moved] = ids.splice(index, 1);
    ids.splice(index + offset, 0, moved);
    run(() => profileService.reorderPhotos(ids));
  };

  const confirmDelete = (photo: ProfilePhoto) =>
    Alert.alert('Delete this photo?', undefined, [
      { text: 'Keep', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: () => run(() => profileService.deletePhoto(photo.id)),
      },
    ]);

  return (
    <StepLayout
      route="Photos"
      wizard={wizard}
      subtitle="Clear, recent photos of the person this profile is for. Your main photo is shown first. Photos are checked before others can see them."
      error={formErrorOf(errors)}
      saving={isSubmitting}
      saveLabel={wizard ? 'Continue' : 'Done'}
      onSave={proceed}
      onSkip={proceed}
    >
      {profile.photos.length === 0 && (
        <EmptyState
          title="No photos yet"
          message="Profiles with photos get more responses."
        />
      )}
      {profile.photos.map((photo, index) => (
        <Card key={photo.id} style={styles.photoCard}>
          <Image
            source={{ uri: mediaUrl(photo.thumbnail_url) }}
            style={styles.thumbnail}
            accessibilityLabel={`Photo ${index + 1}`}
          />
          <View style={styles.details}>
            {photo.is_primary && (
              <AppText variant="bodyStrong" color={colors.primary}>
                Main photo
              </AppText>
            )}
            {photo.status === 'pending' && (
              <AppText variant="caption" color={colors.warning}>
                Waiting for approval
              </AppText>
            )}
            <View style={styles.actions}>
              {!photo.is_primary && (
                <SmallButton
                  label="Make main"
                  disabled={isSubmitting}
                  onPress={() =>
                    run(() => profileService.setPrimaryPhoto(photo.id))
                  }
                />
              )}
              {index > 0 && (
                <SmallButton
                  label="Move up"
                  disabled={isSubmitting}
                  onPress={() => move(index, -1)}
                />
              )}
              {index < profile.photos.length - 1 && (
                <SmallButton
                  label="Move down"
                  disabled={isSubmitting}
                  onPress={() => move(index, 1)}
                />
              )}
              <SmallButton
                label="Delete"
                disabled={isSubmitting}
                onPress={() => confirmDelete(photo)}
              />
            </View>
          </View>
        </Card>
      ))}
      <AppButton
        label="Add a photo"
        variant="secondary"
        loading={isSubmitting}
        onPress={addPhoto}
      />
    </StepLayout>
  );
}

function SmallButton(props: {
  label: string;
  onPress: () => void;
  disabled: boolean;
}) {
  return <AppButton variant="outline" style={styles.smallButton} {...props} />;
}

const THUMBNAIL = 96;

const styles = StyleSheet.create({
  photoCard: {
    flexDirection: 'row',
    gap: spacing.md,
  },
  thumbnail: {
    width: THUMBNAIL,
    height: THUMBNAIL,
    borderRadius: radius.md,
    backgroundColor: colors.disabledBackground,
  },
  details: {
    flex: 1,
    gap: spacing.xs,
  },
  actions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xs,
  },
  smallButton: {
    minHeight: 36,
    paddingHorizontal: spacing.sm,
  },
});
