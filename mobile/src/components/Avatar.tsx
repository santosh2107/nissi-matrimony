import React from 'react';
import { Image, StyleSheet, View } from 'react-native';
import { colors, radius } from '../theme';
import { AppText } from './AppText';
import { PersonPlaceholder } from './PersonPlaceholder';

interface AvatarProps {
  uri?: string;
  initials: string;
  size?: number;
  /** When given and there is no photo, a male or female figure replaces the initials. */
  gender?: string | null;
}

export function Avatar({ uri, initials, size = 48, gender }: AvatarProps) {
  const dimensionStyle = { width: size, height: size, borderRadius: size };

  if (uri) {
    return (
      <Image
        source={{ uri }}
        style={[styles.image, dimensionStyle]}
        accessibilityRole="image"
      />
    );
  }

  if (gender !== undefined) {
    return <PersonPlaceholder gender={gender} size={size} />;
  }

  return (
    <View style={[styles.fallback, dimensionStyle]}>
      <AppText variant="bodyStrong" color={colors.textInverse}>
        {initials}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  image: {
    backgroundColor: colors.border,
  },
  fallback: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
    borderRadius: radius.pill,
  },
});
