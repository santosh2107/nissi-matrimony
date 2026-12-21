/**
 * @format
 */

import React from 'react';
import { TextInput } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';
import {
  AppButton,
  AppTextInput,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components';

async function render(element: React.ReactElement) {
  let tree: ReactTestRenderer.ReactTestRenderer;
  await ReactTestRenderer.act(() => {
    tree = ReactTestRenderer.create(element);
  });
  return tree!;
}

test('AppTextInput forwards typing and exposes its label', async () => {
  const onChangeText = jest.fn();
  const tree = await render(
    <AppTextInput label="Email" onChangeText={onChangeText} />,
  );
  const input = tree.root.findByType(TextInput);

  input.props.onChangeText('a@b.co');

  expect(onChangeText).toHaveBeenCalledWith('a@b.co');
  expect(input.props.accessibilityLabel).toBe('Email');
});

test('AppTextInput shows the error in place of the helper text', async () => {
  const tree = await render(
    <AppTextInput label="Email" helperText="We never share it" error="Required" />,
  );
  const json = JSON.stringify(tree.toJSON());

  expect(json).toContain('Required');
  expect(json).not.toContain('We never share it');
});

test('ErrorState offers a retry only when it can be handled', async () => {
  const onRetry = jest.fn();
  const withRetry = await render(<ErrorState message="Offline" onRetry={onRetry} />);
  withRetry.root.findByType(AppButton).props.onPress();
  expect(onRetry).toHaveBeenCalledTimes(1);

  const withoutRetry = await render(<ErrorState message="Offline" />);
  expect(withoutRetry.root.findAllByType(AppButton)).toHaveLength(0);
});

test('LoadingState and EmptyState render their messages', async () => {
  const loading = await render(<LoadingState message="Fetching" />);
  expect(JSON.stringify(loading.toJSON())).toContain('Fetching');

  const empty = await render(<EmptyState title="No matches yet" />);
  expect(JSON.stringify(empty.toJSON())).toContain('No matches yet');
});
