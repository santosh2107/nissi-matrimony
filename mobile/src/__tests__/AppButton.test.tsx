/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { AppButton } from '../components';

test('AppButton renders its label', async () => {
  let tree: ReactTestRenderer.ReactTestRenderer;
  await ReactTestRenderer.act(() => {
    tree = ReactTestRenderer.create(
      <AppButton label="Get started" onPress={() => {}} />,
    );
  });

  expect(tree!.toJSON()).toBeTruthy();
});
