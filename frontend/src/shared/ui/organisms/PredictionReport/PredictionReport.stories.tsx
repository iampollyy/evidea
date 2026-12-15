import type { Meta, StoryObj } from '@storybook/react-vite';

import {
  belowThresholdHypothesesMock,
  clinicalFactorsMock,
  explanationStatesMock,
  hypothesesMock,
  labFactorsMock,
} from '@/shared/mocks/predictions.mock';
import { PredictionReport } from './PredictionReport';

const meta = {
  title: 'Organisms/PredictionReport',
  component: PredictionReport,
  args: {
    hypotheses: hypothesesMock,
    explanations: explanationStatesMock,
    clinicalFactors: clinicalFactorsMock,
    labFactors: labFactorsMock,
  },
  parameters: {
    layout: 'padded',
  },
  tags: ['autodocs'],
} satisfies Meta<typeof PredictionReport>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};

export const DemoMode: Story = {
  args: {
    isDemo: true,
  },
};

export const ExplanationUnavailable: Story = {
  args: {
    clinicalFactors: [],
    labFactors: [],
    factorsError: 'The explanation for this hypothesis could not be loaded.',
  },
};

export const NoAlert: Story = {
  args: {
    hypotheses: belowThresholdHypothesesMock,
  },
};
