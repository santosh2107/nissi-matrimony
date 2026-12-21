/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import App from '../App';

test('opens on the welcome screen without a saved session', async () => {
  let app: ReactTestRenderer.ReactTestRenderer;
  await ReactTestRenderer.act(async () => {
    app = ReactTestRenderer.create(<App />);
  });
  expect(JSON.stringify(app!.toJSON())).toContain('Create account');
  await ReactTestRenderer.act(async () => app.unmount());
});
