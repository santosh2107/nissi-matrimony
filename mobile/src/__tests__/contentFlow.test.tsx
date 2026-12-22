/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { HomeNotices } from '../screens/home/HomeNotices';
import { openDeepLink } from '../screens/home/deepLinks';
import { InfoPageScreen } from '../screens/profile/InfoPageScreen';
import { apiClient, AppConfig, Banner, PageSlug } from '../services/api';

const { act } = ReactTestRenderer;

const CONFIG: AppConfig = {
  banners_enabled: true,
  maintenance_message: 'Short maintenance tonight at 11 pm.',
  support_email: 'help@example.com',
  support_phone: '+911234567890',
  min_app_version: '',
};

const BANNERS: Banner[] = [
  {
    id: 'b-1',
    title: 'Festive offer',
    body: 'Save on Gold this week',
    link: 'premium',
    link_label: 'See plans',
    tone: 'promo',
  },
];

let app: ReactTestRenderer.ReactTestRenderer;
type Rendered = ReturnType<ReactTestRenderer.ReactTestRenderer['toJSON']>;
const screenText = () => {
  const parts: string[] = [];
  const walk = (node: Rendered | string): void => {
    if (!node) {
      return;
    }
    if (typeof node === 'string') {
      parts.push(node);
    } else if (Array.isArray(node)) {
      node.forEach(walk);
    } else {
      (node.children ?? []).forEach(walk);
    }
  };
  walk(app.toJSON());
  return parts.join('');
};
/** An AppButton by its label. */
const button = (label: string) =>
  app.root.find(
    node =>
      typeof node.type !== 'string' &&
      node.props.label === label &&
      typeof node.props.onPress === 'function',
  );
const reply = (data: unknown) => ({ data: { data } });
const notFound = () =>
  Object.assign(new Error('Request failed with status code 404'), {
    isAxiosError: true,
    response: {
      status: 404,
      data: {
        success: false,
        data: null,
        error: { code: 'NOT_FOUND', message: 'Page not found' },
      },
    },
  });

function mockGet(routes: Record<string, () => unknown>) {
  return jest.spyOn(apiClient, 'get').mockImplementation(async url => {
    const answer = routes[url as string];
    if (!answer) {
      throw new Error(`Unexpected request ${url}`);
    }
    return answer();
  });
}

type Routes = { InfoPage: { slug: PageSlug; title: string } };
const Stack = createNativeStackNavigator<Routes>();

async function openPage(slug: PageSlug, title: string) {
  await act(async () => {
    app = ReactTestRenderer.create(
      <NavigationContainer>
        <Stack.Navigator>
          <Stack.Screen
            name="InfoPage"
            component={InfoPageScreen as React.ComponentType<object>}
            initialParams={{ slug, title }}
          />
        </Stack.Navigator>
      </NavigationContainer>,
    );
  });
}

beforeEach(() => {
  jest.restoreAllMocks();
});

afterEach(async () => {
  await act(async () => app?.unmount());
});

test('home shows the maintenance notice and live banners', async () => {
  mockGet({
    '/app-config': () => reply(CONFIG),
    '/banners': () => reply(BANNERS),
  });
  const opened: string[] = [];
  await act(async () => {
    app = ReactTestRenderer.create(
      <HomeNotices onOpen={link => opened.push(link)} />,
    );
  });
  const text = screenText();
  expect(text).toContain('Short maintenance tonight');
  expect(text).toContain('Festive offer');
  await act(async () => button('See plans').props.onPress());
  expect(opened).toEqual(['premium']);
});

test('home shows nothing extra when notices fail to load', async () => {
  jest.spyOn(apiClient, 'get').mockRejectedValue(new Error('offline'));
  await act(async () => {
    app = ReactTestRenderer.create(<HomeNotices onOpen={() => undefined} />);
  });
  expect(app.toJSON()).toBeNull();
});

test('an information page shows its paragraphs', async () => {
  mockGet({
    '/pages/about': () =>
      reply({
        slug: 'about',
        title: 'About us',
        body: 'We help families meet.\n\nFounded in Kerala.',
        version: 2,
        updated_at: '2026-12-22T10:00:00Z',
      }),
  });
  await openPage('about', 'About us');
  const text = screenText();
  expect(text).toContain('We help families meet.');
  expect(text).toContain('Founded in Kerala.');
});

test('a page not written yet says so, and contact still shows support', async () => {
  mockGet({
    '/pages/contact': () => {
      throw notFound();
    },
    '/app-config': () => reply(CONFIG),
  });
  await openPage('contact', 'Contact us');
  const text = screenText();
  expect(text).toContain('This page is not available yet');
  expect(text).toContain('help@example.com');
  expect(text).toContain('+911234567890');
});

test('a failed page load offers a retry', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new Error('Network Error'))
    .mockResolvedValue(
      reply({
        slug: 'faq',
        title: 'FAQs',
        body: 'How do I sign up?',
        version: 1,
        updated_at: '2026-12-22T10:00:00Z',
      }),
    );
  await openPage('faq', 'FAQs');
  expect(screenText()).toContain('Something went wrong');
  await act(async () => button('Try again').props.onPress());
  expect(screenText()).toContain('How do I sign up?');
  expect(get).toHaveBeenCalledTimes(2);
});

test('a page link from a notice or banner opens the page', () => {
  const navigate = jest.fn();
  const navigation = {
    navigate: jest.fn(),
    getParent: () => ({ navigate }),
  } as unknown as Parameters<typeof openDeepLink>[0];
  expect(openDeepLink(navigation, 'pages/faq')).toBe(true);
  expect(navigate).toHaveBeenCalledWith('Profile', {
    screen: 'InfoPage',
    params: { slug: 'faq', title: 'FAQs' },
    initial: false,
  });
  expect(openDeepLink(navigation, 'pages/blog')).toBe(false);
});
