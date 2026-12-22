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
  /** Compatibility from 0 to 100, shown as a badge; null shows nothing. */
  score?: number | null;
  /** One reason the profile was suggested. */
  highlight?: string;
}

/** One search result: photo, name, age and the main facts. */
export function ProfileCardItem({
  card,
  details,
  onPress,
  score,
  highlight,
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
          {score !== undefined && score !== null && (
            <Badge label={`${score}% match`} strong />
          )}
          {card.id_verified && <Badge label="ID verified" />}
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
        {!!highlight && (
          <AppText variant="caption" color={colors.primary} numberOfLines={2}>
            {highlight}
          </AppText>
        )}
        <AppText variant="caption" color={colors.textDisabled}>
          {card.profile_id}
        </AppText>
      </View>
    </Pressable>
  );
}

function Badge({ label, strong }: { label: string; strong?: boolean }) {
  return (
    <View style={[styles.badge, strong && styles.strongBadge]}>
      <AppText
        variant="caption"
        color={strong ? colors.textInverse : colors.primaryDark}
      >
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
    flexWrap: 'wrap',
    gap: spacing.xs,
  },
  badge: {
    paddingHorizontal: spacing.sm,
    borderRadius: radius.pill,
    backgroundColor: colors.secondaryLight,
  },
  strongBadge: {
    backgroundColor: colors.primary,
  },
});
