import { TextStyle } from 'react-native';

type TypographyVariant =
  | 'displayLg'
  | 'displayMd'
  | 'heading'
  | 'subheading'
  | 'body'
  | 'bodyStrong'
  | 'caption'
  | 'overline';

export const typography: Record<TypographyVariant, TextStyle> = {
  displayLg: { fontSize: 32, lineHeight: 40, fontWeight: '700' },
  displayMd: { fontSize: 26, lineHeight: 34, fontWeight: '700' },
  heading: { fontSize: 20, lineHeight: 28, fontWeight: '600' },
  subheading: { fontSize: 17, lineHeight: 24, fontWeight: '600' },
  body: { fontSize: 15, lineHeight: 22, fontWeight: '400' },
  bodyStrong: { fontSize: 15, lineHeight: 22, fontWeight: '600' },
  caption: { fontSize: 13, lineHeight: 18, fontWeight: '400' },
  overline: {
    fontSize: 11,
    lineHeight: 16,
    fontWeight: '600',
    letterSpacing: 1,
  },
};

export type { TypographyVariant };
