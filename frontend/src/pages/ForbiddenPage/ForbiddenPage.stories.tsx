import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { ForbiddenPage } from './ForbiddenPage';

const meta = {
  title: 'Pages/ForbiddenPage',
  component: ForbiddenPage,
  args: {
    onGoHome: fn(),
  },
  parameters: {
    layout: 'fullscreen',
  },
} satisfies Meta<typeof ForbiddenPage>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
