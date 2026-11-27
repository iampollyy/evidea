import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { PredictionRunError } from './PredictionRunError';

const meta = {
  title: 'Components/PredictionRunError',
  component: PredictionRunError,
  args: {
    outcome: 'failed',
    message: 'RuntimeError: model crashed',
    onRetry: fn(),
    onBack: fn(),
  },
  tags: ['autodocs'],
} satisfies Meta<typeof PredictionRunError>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Failed: Story = {};

export const Unsupported: Story = {
  args: { outcome: 'unsupported', message: null },
};

export const Retrying: Story = {
  args: { isRetrying: true },
};

export const RetryError: Story = {
  args: { retryError: 'No prediction model is active. Ask an administrator to activate one.' },
};
