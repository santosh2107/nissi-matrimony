/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { AppButton } from '../components';
import { ProfileScreen } from '../screens/ProfileScreen';
import { apiClient } from '../services/api';

test('ProfileScreen recovers from a failed health check on retry', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new Error('Network Error'))
    .mockResolvedValueOnce({
      data: {
        success: true,
        data: { database: 'up', cache: 'up' },
        error: null,
      },
    });

  let tree: ReactTestRenderer.ReactTestRenderer;
  await ReactTestRenderer.act(async () => {
    tree = ReactTestRenderer.create(<ProfileScreen />);
  });
  expect(JSON.stringify(tree!.toJSON())).toContain('Network Error');

  await ReactTestRenderer.act(async () => {
    tree.root.findByType(AppButton).props.onPress();
  });
  expect(get).toHaveBeenCalledTimes(2);
  expect(JSON.stringify(tree!.toJSON())).not.toContain('Network Error');
  expect(JSON.stringify(tree!.toJSON())).toContain('Database: ');
});
