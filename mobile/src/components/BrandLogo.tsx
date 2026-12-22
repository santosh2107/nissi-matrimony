import React from 'react';
import { Image, ImageStyle, StyleProp, StyleSheet } from 'react-native';

// The client's logo with its white background made transparent.
const LOGO = require('../assets/logo.png');

interface BrandLogoProps {
  style?: StyleProp<ImageStyle>;
}

/** The Nissi Matrimony logo: name, tagline and mark, as the client drew it. */
export function BrandLogo({ style }: BrandLogoProps) {
  return (
    <Image
      source={LOGO}
      style={[styles.logo, style]}
      resizeMode="contain"
      accessibilityRole="image"
      accessibilityLabel="Nissi Matrimony. Find your life partner."
    />
  );
}

const styles = StyleSheet.create({
  logo: {
    width: '100%',
    height: undefined,
    aspectRatio: 744 / 433,
  },
});
