import React from 'react';
import { StyleSheet, View } from 'react-native';
import { colors } from '../theme';

interface PersonPlaceholderProps {
  /** 'male' or 'female' picks the hair; anything else draws a plain figure. */
  gender?: string | null;
  /** Width and height of the placeholder. */
  size: number;
}

/**
 * Stands in for a member's photo when there is none: the same figure the
 * admin panel draws. Long hair for women, short hair on top for men. Drawn
 * with views on the admin panel's 48-unit grid, so no image is fetched.
 */
export function PersonPlaceholder({ gender, size }: PersonPlaceholderProps) {
  const u = size / 48;
  const kind = gender === 'male' || gender === 'female' ? gender : null;
  const label = kind ? `No photo (${kind})` : 'No photo';
  // The head: a circle of radius 8 centred at (24, 19).
  const head = { left: 16 * u, top: 11 * u, width: 16 * u, height: 16 * u };
  return (
    <View
      accessible
      accessibilityRole="image"
      accessibilityLabel={label}
      style={[styles.box, { width: size, height: size, borderRadius: 8 * u }]}
    >
      {kind === 'female' && (
        // Long hair falls behind the head and onto the shoulders.
        <View
          style={[
            styles.hair,
            {
              left: 13 * u,
              top: 8 * u,
              width: 22 * u,
              height: 24 * u,
              borderTopLeftRadius: 11 * u,
              borderTopRightRadius: 11 * u,
            },
          ]}
        />
      )}
      {kind === 'male' && (
        // The crown of short hair, just above the head.
        <View
          style={[
            styles.hair,
            {
              left: 16 * u,
              top: 9 * u,
              width: 16 * u,
              height: 10 * u,
              borderTopLeftRadius: 8 * u,
              borderTopRightRadius: 8 * u,
            },
          ]}
        />
      )}
      <View style={[styles.figure, styles.head, head, { borderRadius: 8 * u }]}>
        {kind === 'male' && (
          <>
            {/* Hair over the top of the head, cut by a curved hairline. */}
            <View
              style={[
                styles.hair,
                styles.topLeft,
                { width: 16 * u, height: 7 * u },
              ]}
            />
            <View
              style={[
                styles.figure,
                {
                  left: -2 * u,
                  top: 3 * u,
                  width: 20 * u,
                  height: 20 * u,
                  borderRadius: 10 * u,
                },
              ]}
            />
          </>
        )}
      </View>
      {/* Shoulders: the top half of a circle of radius 16 centred at (24, 48). */}
      <View
        style={[
          styles.figure,
          {
            left: 8 * u,
            top: 32 * u,
            width: 32 * u,
            height: 32 * u,
            borderRadius: 16 * u,
          },
        ]}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    overflow: 'hidden',
    backgroundColor: colors.primaryLight,
  },
  head: {
    overflow: 'hidden',
  },
  topLeft: {
    left: 0,
    top: 0,
  },
  // A white figure with plum hair reads clearly even at thumbnail size.
  figure: {
    position: 'absolute',
    backgroundColor: colors.surface,
  },
  hair: {
    position: 'absolute',
    backgroundColor: colors.primary,
  },
});
