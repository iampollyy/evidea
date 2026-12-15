import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { labOrderMock } from '@/shared/mocks/labOrders.mock';
import { LabOrderStatus } from './LabOrderStatus';

const meta = {
  title: 'Components/LabOrderStatus',
  component: LabOrderStatus,
  args: {
    order: labOrderMock,
  },
  tags: ['autodocs'],
} satisfies Meta<typeof LabOrderStatus>;

export default meta;
type Story = StoryObj<typeof meta>;

export const InProgress: Story = {};

export const Received: Story = {
  args: {
    order: { ...labOrderMock, status: 'completed', reportCount: 9 },
    justCompleted: true,
  },
};

export const Failed: Story = {
  args: {
    order: {
      ...labOrderMock,
      status: 'failed',
      errorMessage: 'The lab could not run any of the ordered tests.',
    },
    onReorder: fn(),
  },
};

export const StatusUnavailable: Story = {
  args: {
    statusError: 'Unable to load lab order: HTTP 503',
  },
};
