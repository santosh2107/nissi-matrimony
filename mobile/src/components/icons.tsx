import React from 'react';
import { StyleSheet, View } from 'react-native';
import { AppText } from './AppText';

/**
 * Small icons drawn from views, so they take theme colours and need no icon
 * font or native library.
 */
interface IconProps {
  color: string;
  /** Colour behind the icon, used to cut the notch out of the send arrow. */
  background?: string;
}

export function CameraIcon({ color }: IconProps) {
  return (
    <View style={styles.cameraBox}>
      <View style={[styles.cameraTop, { backgroundColor: color }]} />
      <View style={[styles.cameraBody, { borderColor: color }]}>
        <View style={[styles.cameraLens, { borderColor: color }]} />
      </View>
    </View>
  );
}

export function SendIcon({ color, background = 'transparent' }: IconProps) {
  return (
    <View style={styles.sendBox}>
      <View style={[styles.sendArrow, { borderLeftColor: color }]} />
      <View style={[styles.sendNotch, { borderLeftColor: background }]} />
    </View>
  );
}

export function BellIcon({ color }: IconProps) {
  return (
    <View style={styles.bellBox}>
      <View style={[styles.bellKnob, { backgroundColor: color }]} />
      <View style={[styles.bellDome, { borderColor: color }]} />
      <View style={[styles.bellRim, { backgroundColor: color }]} />
      <View style={[styles.bellClapper, { backgroundColor: color }]} />
    </View>
  );
}

/** An outline star, filled when the profile is saved (shortlisted). */
export function StarIcon({ color, filled = false }: IconProps & { filled?: boolean }) {
  return (
    <AppText variant="heading" color={color} style={styles.star}>
      {filled ? '★' : '☆'}
    </AppText>
  );
}

/** The familiar "dashboard" mark: four panels, two tall and two short. */
export function DashboardIcon({ color }: IconProps) {
  const fill = { backgroundColor: color };
  return (
    <View style={styles.dashBox}>
      <View style={styles.dashColumn}>
        <View style={[styles.dashPanel, styles.dashTall, fill]} />
        <View style={[styles.dashPanel, styles.dashShort, fill]} />
      </View>
      <View style={styles.dashColumn}>
        <View style={[styles.dashPanel, styles.dashShort, fill]} />
        <View style={[styles.dashPanel, styles.dashTall, fill]} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  star: {
    // The glyph's box is taller than the star; size it like the other icons.
    fontSize: 26,
    lineHeight: 30,
  },
  dashBox: {
    width: 22,
    height: 22,
    flexDirection: 'row',
    gap: 2,
  },
  dashColumn: {
    flex: 1,
    gap: 2,
  },
  dashPanel: {
    borderRadius: 2,
  },
  dashTall: {
    height: 12,
  },
  dashShort: {
    height: 8,
  },
  bellBox: {
    width: 22,
    height: 24,
    alignItems: 'center',
  },
  bellKnob: {
    width: 4,
    height: 3,
    borderTopLeftRadius: 2,
    borderTopRightRadius: 2,
  },
  bellDome: {
    width: 16,
    height: 14,
    borderWidth: 2,
    borderBottomWidth: 0,
    borderTopLeftRadius: 8,
    borderTopRightRadius: 8,
  },
  bellRim: {
    width: 22,
    height: 2,
    borderRadius: 1,
  },
  bellClapper: {
    width: 6,
    height: 3,
    marginTop: 1,
    borderBottomLeftRadius: 3,
    borderBottomRightRadius: 3,
  },
  cameraBox: {
    width: 24,
    height: 20,
    alignItems: 'center',
    justifyContent: 'flex-end',
  },
  cameraTop: {
    width: 9,
    height: 3,
    borderTopLeftRadius: 2,
    borderTopRightRadius: 2,
  },
  cameraBody: {
    width: 24,
    height: 16,
    borderWidth: 2,
    borderRadius: 4,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cameraLens: {
    width: 9,
    height: 9,
    borderWidth: 2,
    borderRadius: 5,
  },
  sendBox: {
    width: 20,
    height: 20,
    justifyContent: 'center',
    // The arrow's weight sits left; nudge it to look centred in a circle.
    marginLeft: 4,
  },
  sendArrow: {
    width: 0,
    height: 0,
    borderTopWidth: 9,
    borderBottomWidth: 9,
    borderLeftWidth: 18,
    borderTopColor: 'transparent',
    borderBottomColor: 'transparent',
  },
  sendNotch: {
    position: 'absolute',
    left: 0,
    width: 0,
    height: 0,
    borderTopWidth: 4,
    borderBottomWidth: 4,
    borderLeftWidth: 6,
    borderTopColor: 'transparent',
    borderBottomColor: 'transparent',
  },
});
