/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { BottomTabNavigator } from '../navigation/BottomTabNavigator';

test('BottomTabNavigator renders the five expected tabs', async () => {
  jest.useFakeTimers();

  let tree: ReactTestRenderer.ReactTestRenderer;
  await ReactTestRenderer.act(() => {
    tree = ReactTestRenderer.create(
      <NavigationContainer>
        <BottomTabNavigator />
      </NavigationContainer>,
    );
  });

  const json = JSON.stringify(tree!.toJSON());
  ['Home', 'Discover', 'Interests', 'Chat', 'Profile'].forEach(label => {
    expect(json).toContain(label);
  });

  ReactTestRenderer.act(() => {
    tree.unmount();
  });
  jest.useRealTimers();
});
