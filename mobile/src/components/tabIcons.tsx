import React from 'react';
import { StyleSheet, View } from 'react-native';

/**
 * The bottom-bar icons, drawn from views in one size (24) and stroke (2) so
 * they match each other and take the tab's tint colour.
 */
interface TabIconProps {
  color: string;
}

export function HomeIcon({ color }: TabIconProps) {
  return (
    <View style={styles.box}>
      <View style={[styles.roof, { borderBottomColor: color }]} />
      <View style={[styles.house, { borderColor: color }]}>
        <View style={[styles.door, { backgroundColor: color }]} />
      </View>
    </View>
  );
}

export function SearchIcon({ color }: TabIconProps) {
  return (
    <View style={styles.box}>
      <View style={[styles.lens, { borderColor: color }]} />
      <View style={[styles.handle, { backgroundColor: color }]} />
    </View>
  );
}

export function HeartIcon({ color }: TabIconProps) {
  const fill = { backgroundColor: color };
  return (
    <View style={styles.box}>
      <View style={styles.heart}>
        <View style={[styles.heartLobe, styles.heartLeft, fill]} />
        <View style={[styles.heartLobe, styles.heartRight, fill]} />
        <View style={[styles.heartPoint, fill]} />
      </View>
    </View>
  );
}

export function ChatIcon({ color }: TabIconProps) {
  return (
    <View style={styles.box}>
      <View style={[styles.bubble, { borderColor: color }]}>
        <View style={[styles.bubbleDot, { backgroundColor: color }]} />
        <View style={[styles.bubbleDot, { backgroundColor: color }]} />
        <View style={[styles.bubbleDot, { backgroundColor: color }]} />
      </View>
      <View style={[styles.tail, { borderTopColor: color }]} />
    </View>
  );
}

export function PersonIcon({ color }: TabIconProps) {
  return (
    <View style={styles.box}>
      <View style={[styles.head, { borderColor: color }]} />
      <View style={[styles.shoulders, { borderColor: color }]} />
    </View>
  );
}

const STROKE = 2;

const styles = StyleSheet.create({
  box: {
    width: 24,
    height: 24,
    alignItems: 'center',
    justifyContent: 'center',
  },
  roof: {
    width: 0,
    height: 0,
    borderLeftWidth: 11,
    borderRightWidth: 11,
    borderBottomWidth: 9,
    borderLeftColor: 'transparent',
    borderRightColor: 'transparent',
  },
  house: {
    width: 16,
    height: 11,
    borderWidth: STROKE,
    borderTopWidth: 0,
    borderBottomLeftRadius: 2,
    borderBottomRightRadius: 2,
    alignItems: 'center',
    justifyContent: 'flex-end',
  },
  door: {
    width: 4,
    height: 6,
    borderTopLeftRadius: 2,
    borderTopRightRadius: 2,
  },
  lens: {
    position: 'absolute',
    top: 2,
    left: 2,
    width: 15,
    height: 15,
    borderWidth: STROKE + 0.5,
    borderRadius: 8,
  },
  handle: {
    position: 'absolute',
    right: 1,
    bottom: 3,
    width: 8,
    height: 3,
    borderRadius: 2,
    transform: [{ rotate: '45deg' }],
  },
  heart: {
    width: 22,
    height: 20,
  },
  heartLobe: {
    position: 'absolute',
    top: 0,
    width: 12,
    height: 12,
    borderRadius: 6,
  },
  heartLeft: {
    left: 0,
  },
  heartRight: {
    right: 0,
  },
  heartPoint: {
    position: 'absolute',
    left: 4,
    top: 3,
    width: 14,
    height: 14,
    transform: [{ rotate: '45deg' }],
  },
  bubble: {
    width: 22,
    height: 16,
    borderWidth: STROKE,
    borderRadius: 6,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  bubbleDot: {
    width: 3,
    height: 3,
    borderRadius: 2,
  },
  tail: {
    alignSelf: 'flex-start',
    marginLeft: 4,
    width: 0,
    height: 0,
    borderTopWidth: 5,
    borderRightWidth: 5,
    borderRightColor: 'transparent',
  },
  head: {
    width: 10,
    height: 10,
    borderWidth: STROKE,
    borderRadius: 5,
  },
  shoulders: {
    marginTop: 2,
    width: 18,
    height: 9,
    borderWidth: STROKE,
    borderBottomWidth: 0,
    borderTopLeftRadius: 9,
    borderTopRightRadius: 9,
  },
});
