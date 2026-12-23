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

/**
 * One profile in a list: a large photo with the name over it, as dating and
 * matrimony apps show people, then work, place and why it was suggested.
 */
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
  const hasScore = score !== undefined && score !== null;
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={`${name}${
        card.age ? `, ${card.age}` : ''
      }. Open profile`}
      style={({ pressed }) => [styles.card, pressed && styles.pressed]}
    >
      <View style={styles.photoWrap}>
        {card.photo_url ? (
          <Image
            source={{ uri: mediaUrl(card.photo_url) }}
            style={styles.photo}
            resizeMode="cover"
          />
        ) : (
          <View style={[styles.photo, styles.noPhoto]}>
            <View style={styles.initialsRing}>
              <AppText variant="displayLg" color={colors.textInverse}>
                {name.charAt(0).toUpperCase()}
              </AppText>
            </View>
          </View>
        )}

        <View style={styles.topRow}>
          <View style={styles.tags}>
            {card.id_verified && <Tag label="ID verified" tone="verified" />}
            {card.is_new && <Tag label="New" />}
            {card.active_recently && <Tag label="Active recently" />}
          </View>
          {hasScore && (
            <View style={styles.score}>
              <AppText variant="caption" color={colors.textInverse}>
                {`${score}% match`}
              </AppText>
            </View>
          )}
        </View>

        <View style={styles.nameBand}>
          <AppText
            variant="heading"
            color={colors.textInverse}
            numberOfLines={1}
          >
            {name}
            {card.age ? `, ${card.age}` : ''}
          </AppText>
          {!!details && (
            <AppText
              variant="caption"
              color={colors.textInverse}
              numberOfLines={1}
            >
              {details}
            </AppText>
          )}
        </View>
      </View>

      <View style={styles.body}>
        {!!work && (
          <AppText variant="bodyStrong" numberOfLines={1}>
            {work}
          </AppText>
        )}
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
          <View style={styles.highlight}>
            <AppText variant="caption" color={colors.primaryDark} numberOfLines={2}>
              {highlight}
            </AppText>
          </View>
        )}
        <AppText variant="caption" color={colors.textDisabled}>
          {card.profile_id}
        </AppText>
      </View>
    </Pressable>
  );
}

function Tag({ label, tone }: { label: string; tone?: 'verified' }) {
  return (
    <View style={[styles.tag, tone === 'verified' && styles.tagVerified]}>
      <AppText
        variant="caption"
        color={tone === 'verified' ? colors.textInverse : colors.primaryDark}
      >
        {label}
      </AppText>
    </View>
  );
}

const PHOTO_HEIGHT = 300;

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    overflow: 'hidden',
    // A soft lift so each card reads as its own thing.
    elevation: 3,
    shadowColor: colors.textPrimary,
    shadowOpacity: 0.08,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
  },
  pressed: {
    opacity: 0.9,
    transform: [{ scale: 0.99 }],
  },
  photoWrap: {
    height: PHOTO_HEIGHT,
    backgroundColor: colors.border,
  },
  photo: {
    width: '100%',
    height: '100%',
  },
  noPhoto: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
  },
  initialsRing: {
    width: 112,
    height: 112,
    borderRadius: radius.pill,
    borderWidth: 2,
    borderColor: colors.textInverse,
    alignItems: 'center',
    justifyContent: 'center',
  },
  topRow: {
    position: 'absolute',
    top: spacing.sm,
    left: spacing.sm,
    right: spacing.sm,
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.sm,
  },
  tags: {
    flex: 1,
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xs,
  },
  tag: {
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radius.pill,
    backgroundColor: colors.surface,
  },
  tagVerified: {
    backgroundColor: colors.success,
  },
  score: {
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
    borderWidth: 2,
    borderColor: colors.textInverse,
  },
  nameBand: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    gap: 2,
    backgroundColor: colors.overlay,
  },
  body: {
    padding: spacing.md,
    gap: spacing.xs,
  },
  highlight: {
    alignSelf: 'flex-start',
    marginTop: spacing.xs,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radius.md,
    backgroundColor: colors.primaryLight,
  },
});
