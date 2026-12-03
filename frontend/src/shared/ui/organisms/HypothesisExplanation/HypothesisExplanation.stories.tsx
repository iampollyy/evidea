import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { explanationStatesMock, hypothesesMock } from '@/shared/mocks/predictions.mock';
import { HypothesisExplanation } from './HypothesisExplanation';

const meta = {
  title: 'Organisms/HypothesisExplanation',
  component: HypothesisExplanation,
  args: {
    hypothesis: hypothesesMock[0],
    explanation: explanationStatesMock[hypothesesMock[0].id],
    onBack: fn(),
    onRetry: fn(),
  },
  parameters: {
    layout: 'padded',
  },
  tags: ['autodocs'],
} satisfies Meta<typeof HypothesisExplanation>;

export default meta;
type Story = StoryObj<typeof meta>;

export const TopRanked: Story = {};

export const LowerRanked: Story = {
  args: {
    hypothesis: hypothesesMock[2],
    explanation: explanationStatesMock[hypothesesMock[2].id],
  },
};

export const DemoMode: Story = {
  args: {
    isDemo: true,
  },
};

export const LoadFailed: Story = {
  args: {
    explanation: { status: 'error', message: 'Unable to load explanations: HTTP 503' },
  },
};
