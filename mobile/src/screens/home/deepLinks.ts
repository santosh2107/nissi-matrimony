import { NavigationProp, ParamListBase } from '@react-navigation/native';

const PAGES = {
  about: 'About us',
  faq: 'FAQs',
  terms: 'Terms of use',
  privacy: 'Privacy policy',
  contact: 'Contact us',
} as const;

/**
 * Opens the screen a notice points to. Links are paths from the server, such as
 * "matches" or "chat/<id>"; an unknown link opens nothing.
 */
export function openDeepLink(
  navigation: NavigationProp<ParamListBase>,
  link: string,
): boolean {
  const [section] = link.split('/');
  const tabs = navigation.getParent();
  switch (section) {
    case 'dashboard':
      navigation.navigate('Dashboard');
      return true;
    case 'matches':
      navigation.navigate('Matches');
      return true;
    case 'interests':
    case 'connections':
      tabs?.navigate('Interests', { screen: 'InterestsHome' });
      return true;
    case 'chat':
      tabs?.navigate('Chat', { screen: 'Conversations' });
      return true;
    case 'verification':
      tabs?.navigate('Profile', { screen: 'Verification', initial: false });
      return true;
    case 'payments':
      tabs?.navigate('Profile', { screen: 'PaymentHistory', initial: false });
      return true;
    case 'premium':
      tabs?.navigate('Profile', { screen: 'Premium', initial: false });
      return true;
    case 'pages': {
      const slug = link.split('/')[1];
      const page = PAGES[slug as keyof typeof PAGES];
      if (!page) {
        return false;
      }
      tabs?.navigate('Profile', {
        screen: 'InfoPage',
        params: { slug, title: page },
        initial: false,
      });
      return true;
    }
    default:
      return false;
  }
}
