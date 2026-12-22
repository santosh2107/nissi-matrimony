import React from 'react';
import { Image, StyleSheet, View } from 'react-native';
import { AppButton, AppText, Card, FormScreen } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { mediaUrl, profileService } from '../../services/api';
import { useProfile } from '../../store/ProfileContext';
import { colors, radius, spacing } from '../../theme';
import {
  DIETS,
  FAMILY_TYPES,
  FAMILY_VALUES,
  FIELD_LABELS,
  HABITS,
  heightLabel,
  INCOME_RANGES,
  labelOf,
  MARITAL_STATUSES,
} from './options';
import { formErrorOf, StepProps, useStep } from './StepLayout';

type Row = [string, string | number | null | undefined];

export function PreviewScreen(props: StepProps<'Preview'>) {
  const { profile, proceed } = useStep(props);
  const { setProfile } = useProfile();
  const { submit, isSubmitting, errors } = useSubmit();
  const canSubmit = profile.status === 'draft' || profile.status === 'rejected';
  const missing = profile.missing_for_submission;
  const primary = profile.photos.find(photo => photo.is_primary);

  const sections: { title: string; rows: Row[] }[] = [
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
        ['Qualification', profile.education.degree],
        ['College', profile.education.institution],
        ['Occupation', profile.profession.occupation],
        ['Company', profile.profession.company],
        ['Income', labelOf(INCOME_RANGES, profile.profession.income_range)],
      ],
    },
    {
      title: 'Family',
      rows: [
        ["Father's occupation", profile.family.father_occupation],
        ["Mother's occupation", profile.family.mother_occupation],
        ['Brothers', profile.family.brothers],
        ['Sisters', profile.family.sisters],
        ['Family type', labelOf(FAMILY_TYPES, profile.family.family_type)],
        ['Family values', labelOf(FAMILY_VALUES, profile.family.family_values)],
      ],
    },
    {
      title: 'Lifestyle',
      rows: [
        ['Diet', labelOf(DIETS, profile.lifestyle.diet)],
        ['Smoking', labelOf(HABITS, profile.lifestyle.smoking)],
        ['Drinking', labelOf(HABITS, profile.lifestyle.drinking)],
        ['Hobbies', profile.lifestyle.hobbies.join(', ')],
      ],
    },
  ];

  return (
    <FormScreen
      belowHeader
      title={profile.full_name ?? 'Your profile'}
      subtitle={`Profile ID ${profile.profile_id}. This is how members will see your profile; income follows your privacy settings.`}
      error={formErrorOf(errors)}
    >
      {primary ? (
        <Image
          source={{ uri: mediaUrl(primary.url) }}
          style={[
            styles.photo,
            { aspectRatio: primary.width / primary.height },
          ]}
          accessibilityLabel="Main photo"
        />
      ) : (
        <AppText color={colors.textSecondary}>No photo added.</AppText>
      )}
      {!!profile.about_me && (
        <Card>
          <AppText variant="subheading">About</AppText>
          <AppText>{profile.about_me}</AppText>
        </Card>
      )}
      {sections.map(section => (
        <Card key={section.title} style={styles.section}>
          <AppText variant="subheading">{section.title}</AppText>
          {section.rows
            .filter(
              ([, value]) =>
                value !== null && value !== undefined && value !== '',
            )
            .map(([label, value]) => (
              <View key={label} style={styles.row}>
                <AppText variant="caption" color={colors.textSecondary}>
                  {label}
                </AppText>
                <AppText style={styles.value}>{String(value)}</AppText>
              </View>
            ))}
        </Card>
      ))}
      {canSubmit && missing.length > 0 && (
        <Card>
          <AppText variant="bodyStrong">Needed before you can submit</AppText>
          <AppText color={colors.textSecondary}>
            {missing.map(field => FIELD_LABELS[field] ?? field).join(', ')}
          </AppText>
        </Card>
      )}
      {canSubmit ? (
        <AppButton
          label="Submit for approval"
          loading={isSubmitting}
          disabled={missing.length > 0}
          onPress={() =>
            submit(async () => {
              setProfile(await profileService.submit());
              proceed();
            })
          }
        />
      ) : (
        <AppButton label="Done" variant="outline" onPress={proceed} />
      )}
    </FormScreen>
  );
}

const styles = StyleSheet.create({
  photo: {
    width: '100%',
    borderRadius: radius.lg,
    backgroundColor: colors.disabledBackground,
  },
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
