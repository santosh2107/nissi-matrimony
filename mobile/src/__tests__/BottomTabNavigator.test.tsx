/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { BottomTabNavigator } from '../navigation/BottomTabNavigator';
import { apiClient } from '../services/api';
import { AuthProvider } from '../store/AuthContext';

type Rendered = ReturnType<ReactTestRenderer.ReactTestRenderer['toJSON']>;

/** All text on screen, from the rendered tree's children only: nested
 * navigators make the full tree circular. */
function textOf(tree: ReactTestRenderer.ReactTestRenderer): string {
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
  walk(tree.toJSON());
  return parts.join('');
}

test('BottomTabNavigator renders the five expected tabs', async () => {
  jest.useFakeTimers();
  // The Home tab loads matches as soon as it opens.
  jest
    .spyOn(apiClient, 'get')
    .mockResolvedValue({ data: { data: [], meta: { total: 0 } } });

  let tree: ReactTestRenderer.ReactTestRenderer;
  await ReactTestRenderer.act(async () => {
    tree = ReactTestRenderer.create(
      <AuthProvider>
        <NavigationContainer>
          <BottomTabNavigator />
        </NavigationContainer>
      </AuthProvider>,
    );
  });

  const json = textOf(tree!);
  ['Home', 'Discover', 'Interests', 'Chat', 'Profile'].forEach(label => {
    expect(json).toContain(label);
  });

  await ReactTestRenderer.act(async () => {
    tree.unmount();
  });
  jest.useRealTimers();
});
