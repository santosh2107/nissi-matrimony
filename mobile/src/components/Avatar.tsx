import React from 'react';
import { Image, StyleSheet, View } from 'react-native';
import { colors, radius } from '../theme';
import { AppText } from './AppText';

interface AvatarProps {
  uri?: string;
  initials: string;
  size?: number;
}

export function Avatar({ uri, initials, size = 48 }: AvatarProps) {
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
