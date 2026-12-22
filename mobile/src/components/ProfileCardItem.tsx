import React from 'react';
import { Image, Pressable, StyleSheet, View } from 'react-native';
import { mediaUrl, ProfileCard } from '../services/api';
import { colors, radius, spacing } from '../theme';
import { AppText } from './AppText';

interface ProfileCardItemProps {
  card: ProfileCard;
  /** Extra details line, such as "5' 4\" · Never married". */
  details: string;
  onPress: () => void;
}

/** One search result: photo, name, age and the main facts. */
export function ProfileCardItem({
  card,
  details,
  onPress,
}: ProfileCardItemProps) {
  const place = [card.city, card.state].filter(Boolean).join(', ');
  const name = card.full_name ?? card.profile_id;
  const work = [card.occupation, card.education].filter(Boolean).join(' · ');
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={`${name}${
        card.age ? `, ${card.age}` : ''
      }. Open profile`}
      style={({ pressed }) => [styles.card, pressed && styles.pressed]}
    >
      {card.photo_url ? (
        <Image
          source={{ uri: mediaUrl(card.photo_url) }}
          style={styles.photo}
        />
      ) : (
        <View style={[styles.photo, styles.noPhoto]}>
          <AppText variant="heading" color={colors.textInverse}>
            {name.charAt(0).toUpperCase()}
          </AppText>
        </View>
      )}
      <View style={styles.text}>
        <View style={styles.badges}>
          {card.is_new && <Badge label="New" />}
          {card.active_recently && <Badge label="Active recently" />}
        </View>
        <AppText variant="subheading" numberOfLines={1}>
          {name}
          {card.age ? `, ${card.age}` : ''}
        </AppText>
        {!!details && (
          <AppText
            variant="caption"
            color={colors.textSecondary}
            numberOfLines={1}
          >
            {details}
          </AppText>
        )}
        {!!work && <AppText numberOfLines={1}>{work}</AppText>}
        {!!place && (
          <AppText
            variant="caption"
            color={colors.textSecondary}
            numberOfLines={1}
          >
            {place}
          </AppText>
        )}
        <AppText variant="caption" color={colors.textDisabled}>
          {card.profile_id}
        </AppText>
      </View>
    </Pressable>
  );
}

function Badge({ label }: { label: string }) {
  return (
    <View style={styles.badge}>
      <AppText variant="caption" color={colors.primaryDark}>
        {label}
      </AppText>
    </View>
  );
}

const PHOTO_SIZE = 96;

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    gap: spacing.md,
    padding: spacing.md,
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
  },
  pressed: {
    opacity: 0.85,
  },
  photo: {
    width: PHOTO_SIZE,
    height: PHOTO_SIZE,
    borderRadius: radius.md,
    backgroundColor: colors.border,
  },
  noPhoto: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
  },
  text: {
    flex: 1,
    gap: spacing.xs,
  },
  badges: {
    flexDirection: 'row',
    gap: spacing.xs,
  },
  badge: {
    paddingHorizontal: spacing.sm,
    borderRadius: radius.pill,
    backgroundColor: colors.secondaryLight,
  },
});
