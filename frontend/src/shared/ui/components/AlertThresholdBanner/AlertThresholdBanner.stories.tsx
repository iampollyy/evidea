import type { Meta, StoryObj } from '@storybook/react-vite';

import { AlertThresholdBanner } from './AlertThresholdBanner';

const meta = {
  title: 'Components/AlertThresholdBanner',
  component: AlertThresholdBanner,
  parameters: {
    layout: 'padded',
  },
  tags: ['autodocs'],
} satisfies Meta<typeof AlertThresholdBanner>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
