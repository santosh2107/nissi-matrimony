import React, { useCallback, useEffect, useState } from 'react';
import { NavigationProp, useNavigation } from '@react-navigation/native';
import {
  Image,
  ScrollView,
  StyleSheet,
  useWindowDimensions,
  View,
} from 'react-native';
import {
  AppText,
  Card,
  ErrorState,
  InfoRow,
  InfoSection,
  LoadingState,
  PersonPlaceholder,
} from '../../components';
import {
  BottomTabParamList,
  ProfileDetailParams,
} from '../../navigation/types';
import { CompatibilitySection } from '../matches/CompatibilitySection';
import { ProfileActions } from '../connections/ProfileActions';
import {
  discoveryService,
  mediaUrl,
  normalizeApiError,
  PublicProfile,
} from '../../services/api';
import { colors, radius, spacing } from '../../theme';
import {
  DIETS,
  FAMILY_TYPES,
  FAMILY_VALUES,
  HABITS,
  heightLabel,
  INCOME_RANGES,
  labelOf,
  MARITAL_STATUSES,
} from '../profile/options';

type Props = { route: { params: ProfileDetailParams } };

type Detail =
  | { status: 'loading' }
  | { status: 'error'; message: string; missing: boolean }
  | { status: 'ready'; profile: PublicProfile };

export function ProfileDetailScreen({ route }: Props) {
  const { id } = route.params;
  const [detail, setDetail] = useState<Detail>({ status: 'loading' });

  const reload = useCallback(async () => {
    setDetail({ status: 'loading' });
    try {
      setDetail({
        status: 'ready',
        profile: await discoveryService.getProfile(id),
      });
      // Counting the view must never get in the way of reading the profile.
      discoveryService.recordView(id).catch(() => undefined);
    } catch (error) {
      const failure = normalizeApiError(error);
      setDetail({
        status: 'error',
        message: failure.message,
        missing: failure.code === 'NOT_FOUND',
      });
    }
  }, [id]);

  useEffect(() => {
    reload();
  }, [reload]);

  if (detail.status === 'loading') {
    return <LoadingState message="Opening profile…" />;
  }
  if (detail.status === 'error') {
    return detail.missing ? (
      <ErrorState
        title="Profile not available"
        message="This profile has been hidden or is no longer available."
      />
    ) : (
      <ErrorState
        title="Could not open the profile"
        message={detail.message}
        onRetry={reload}
      />
    );
  }
  return <ProfileView profile={detail.profile} />;
}

function ProfileView({ profile }: { profile: PublicProfile }) {
  const navigation = useNavigation<NavigationProp<BottomTabParamList>>();
  const { width } = useWindowDimensions();
  const photoWidth = width - spacing.lg * 2;
  const sections: { title: string; rows: InfoRow[] }[] = [
    {
      title: 'Basic details',
      rows: [
        ['Age', profile.age],
        ['Marital status', labelOf(MARITAL_STATUSES, profile.marital_status)],
        ['Height', heightLabel(profile.height_cm)],
        ['Mother tongue', profile.mother_tongue],
        ['Religion', profile.religion],
        ['Community', profile.community],
        [
          'Lives in',
          [profile.city, profile.state, profile.country]
            .filter(Boolean)
            .join(', '),
        ],
      ],
    },
    {
      title: 'Education and career',
      rows: [
        ['Qualification', profile.degree],
        ['College', profile.institution],
        ['Occupation', profile.occupation],
        ['Company', profile.company],
        ['Income', labelOf(INCOME_RANGES, profile.income_range)],
      ],
    },
    {
      title: 'Family',
      rows: [
        ["Father's occupation", profile.father_occupation],
        ["Mother's occupation", profile.mother_occupation],
        ['Brothers', profile.brothers],
        ['Sisters', profile.sisters],
        ['Family type', labelOf(FAMILY_TYPES, profile.family_type)],
        ['Family values', labelOf(FAMILY_VALUES, profile.family_values)],
      ],
    },
    {
      title: 'Lifestyle',
      rows: [
        ['Diet', labelOf(DIETS, profile.diet)],
        ['Smoking', labelOf(HABITS, profile.smoking)],
        ['Drinking', labelOf(HABITS, profile.drinking)],
        ['Hobbies', profile.hobbies.join(', ')],
      ],
    },
  ];

  return (
    <ScrollView contentContainerStyle={styles.content}>
      {profile.photos.length > 0 ? (
        <ScrollView
          horizontal
          pagingEnabled
          showsHorizontalScrollIndicator={false}
          style={{ width: photoWidth }}
        >
          {profile.photos.map((photo, index) => (
            <Image
              key={photo.id}
              source={{ uri: mediaUrl(photo.url) }}
              style={[styles.photo, { width: photoWidth, height: photoWidth }]}
              accessibilityLabel={`Photo ${index + 1} of ${
                profile.photos.length
              }`}
            />
          ))}
        </ScrollView>
      ) : (
        <View style={[styles.photo, styles.noPhoto, { width: photoWidth }]}>
          <PersonPlaceholder gender={profile.gender} size={photoWidth * 0.4} />
          <AppText color={colors.textSecondary}>No photo to show</AppText>
        </View>
      )}
      <View style={styles.title}>
        <AppText variant="displayMd">
          {profile.full_name ?? profile.profile_id}
          {profile.age ? `, ${profile.age}` : ''}
        </AppText>
        <AppText color={colors.textSecondary}>
          Profile ID {profile.profile_id}
          {profile.active_recently ? ' · Active recently' : ''}
          {profile.id_verified ? ' · ID verified' : ''}
        </AppText>
      </View>
      {!!profile.about_me && (
        <Card style={styles.about}>
          <AppText variant="subheading">About</AppText>
          <AppText>{profile.about_me}</AppText>
        </Card>
      )}
      <ProfileActions
        profileId={profile.id}
        name={profile.full_name ?? profile.profile_id}
        onBlocked={() => navigation.goBack()}
        onOpenChat={conversationId =>
          navigation.navigate('Chat', {
            screen: 'Conversation',
            // Keep the conversation list beneath, so Back leads to it.
            initial: false,
            params: {
              conversationId,
              name: profile.full_name ?? profile.profile_id,
            },
          })
        }
      />
      <CompatibilitySection profileId={profile.id} />
      {sections.map(section => (
        <InfoSection key={section.title} {...section} />
      ))}
      <AppText variant="caption" color={colors.textSecondary}>
        Contact details are shared only between connected members, and only if
        the member allows it in their privacy settings.
      </AppText>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    gap: spacing.md,
    padding: spacing.lg,
  },
  photo: {
    borderRadius: radius.lg,
    backgroundColor: colors.disabledBackground,
  },
  noPhoto: {
    aspectRatio: 1.4,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
    backgroundColor: colors.primaryLight,
  },
  title: {
    gap: spacing.xs,
  },
  about: {
    gap: spacing.xs,
  },
});
