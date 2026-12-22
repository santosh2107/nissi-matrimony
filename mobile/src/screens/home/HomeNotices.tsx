import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { AppButton, AppText, Card } from '../../components';
import { Banner, contentService } from '../../services/api';
import { colors, spacing } from '../../theme';

interface Notices {
  maintenance: string;
  banners: Banner[];
}

/**
 * Staff notices above the matches: the maintenance message and live banners.
 * Optional extras: while loading, or if they fail to load, nothing is shown and the
 * matches below work as usual.
 */
export function HomeNotices({ onOpen }: { onOpen: (link: string) => void }) {
  const [notices, setNotices] = useState<Notices | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      contentService.appConfig().catch(() => null),
      contentService.banners().catch(() => [] as Banner[]),
    ]).then(([config, banners]) => {
      if (active) {
        // Anything unexpected from the server shows nothing rather than breaking Home.
        const message = config?.maintenance_message;
        setNotices({
          maintenance: typeof message === 'string' ? message : '',
          banners: Array.isArray(banners) ? banners : [],
        });
      }
    });
    return () => {
      active = false;
    };
  }, []);

  if (!notices || (!notices.maintenance && notices.banners.length === 0)) {
    return null;
  }
  return (
    <View style={styles.notices}>
      {notices.maintenance ? (
        <Card style={styles.maintenance}>
          <AppText variant="bodyStrong" color={colors.warning}>
            Notice
          </AppText>
          <AppText>{notices.maintenance}</AppText>
        </Card>
      ) : null}
      {notices.banners.map(banner => (
        <Card
          key={banner.id}
          style={banner.tone === 'promo' ? styles.promo : styles.info}
        >
          <AppText variant="subheading">{banner.title}</AppText>
          <AppText color={colors.textSecondary}>{banner.body}</AppText>
          {banner.link && banner.link_label ? (
            <AppButton
              label={banner.link_label}
              variant="outline"
              onPress={() => onOpen(banner.link!)}
            />
          ) : null}
        </Card>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  notices: { gap: spacing.sm },
  maintenance: {
    gap: spacing.xs,
    borderColor: colors.warning,
  },
  info: { gap: spacing.sm },
  promo: {
    gap: spacing.sm,
    backgroundColor: colors.secondaryLight,
    borderColor: colors.secondary,
  },
});
